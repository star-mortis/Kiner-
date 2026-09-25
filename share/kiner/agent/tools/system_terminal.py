from __future__ import annotations

import os
import shlex
import struct
import subprocess

from PyQt6.QtCore import QObject, QThread, pyqtSignal

if os.name == "nt":
    from winpty import PTY as _WinPTY
else:
    import fcntl
    import pty
    import termios


class _UnixPTY:
    """Small PTY adapter with the subset of the winpty API used by Kiner."""

    def __init__(self, cols: int, rows: int) -> None:
        self._cols = cols
        self._rows = rows
        self._master: int | None = None
        self._process: subprocess.Popen[bytes] | None = None

    def spawn(self, command: str, env: str | None = None) -> None:
        master, slave = pty.openpty()
        self._master = master
        self.set_size(self._cols, self._rows)
        environment = os.environ.copy()
        if env:
            environment.update(
                item.split("=", 1)
                for item in env.split("\0")
                if "=" in item
            )
        self._process = subprocess.Popen(
            command,
            shell=True,
            executable="/bin/zsh" if os.path.exists("/bin/zsh") else "/bin/bash",
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env=environment,
            close_fds=True,
        )
        os.close(slave)

    def read(self) -> str:
        if self._master is None:
            return ""
        try:
            return os.read(self._master, 4096).decode(
                "utf-8", errors="replace"
            )
        except OSError:
            return ""

    def write(self, text: str) -> None:
        if self._master is None:
            raise OSError("PTY is not open")
        os.write(self._master, text.encode("utf-8"))

    def set_size(self, cols: int, rows: int) -> None:
        self._cols, self._rows = cols, rows
        if self._master is not None:
            fcntl.ioctl(
                self._master,
                termios.TIOCSWINSZ,
                struct.pack("HHHH", rows, cols, 0, 0),
            )

    def isalive(self) -> bool:
        return self._process is not None and self._process.poll() is None

    def close(self) -> None:
        if self._process is not None and self.isalive():
            self._process.terminate()
            try:
                self._process.wait(timeout=1)
            except subprocess.TimeoutExpired:
                self._process.kill()
        if self._master is not None:
            os.close(self._master)
            self._master = None


class PtyReaderThread(QThread):
    """Background thread that continuously reads output from the PTY.

    Runs a ``while`` loop calling ``_pty.read()`` and emits each
    chunk via ``output_received``.  Exits when the PTY is no longer
    alive or ``stop()`` is called.  ``read()`` returns plain ``str``
    so no decoding is needed.
    """

    output_received = pyqtSignal(str)
    reader_finished = pyqtSignal()

    def __init__(
        self,
        pty: object,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._pty = pty
        self._running = False

    def run(self) -> None:
        self._running = True
        while self._running and self._pty.isalive():
            try:
                data = self._pty.read()
            except Exception:
                break

            if data is None:
                break
            text = data if isinstance(data, str) else str(data)
            if text:
                self.output_received.emit(text)

        self.reader_finished.emit()

    def stop(self) -> None:
        """Signal the loop to exit on the next iteration."""
        self._running = False


class SystemTerminal(QObject):
    """PTY-backed system terminal using ``pywinpty``.

    Two modes:

    - **persistent**: ``start_persistent()`` spawns an interactive
      ``cmd.exe`` and keeps it alive.  Use ``write_command()`` to
      inject commands via stdin.  Output is emitted continuously via
      ``data_received``.
    - **one-shot**: ``execute(command)`` spawns ``cmd.exe /c <command>``
      and emits ``finished`` when the process exits.
    """

    data_received = pyqtSignal(str)
    finished = pyqtSignal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pty: _WinPTY | _UnixPTY | None = None
        self._reader: PtyReaderThread | None = None
        self._persistent = False

    # ── one-shot API ────────────────────────────────────────────────

    def execute(self, command: str) -> None:
        """Launch *command* in a non-blocking PTY (one-shot)."""
        self._cleanup()
        self._persistent = False

        self._pty = self._new_pty()
        if os.name == "nt":
            spawn_cmd = f'cmd.exe /s /c "{command}"'
        else:
            spawn_cmd = f"/bin/sh -lc {shlex.quote(command)}"
        print(f"[SystemTerminal] execute: spawning {spawn_cmd!r}")
        env_block = self._build_env_block()
        self._pty.spawn(spawn_cmd, env=env_block)
        self._start_reader()

    # ── persistent API ───────────────────────────────────────────────

    def start_persistent(self) -> None:
        """Launch an interactive ``cmd.exe`` that stays alive across commands.

        The working directory is locked to the project root by injecting
        a ``cd /d`` command right after spawning.  Critical PATH entries
        (e.g. npm global bin) are also injected so that tools like
        ``claude`` are always discoverable.
        """
        self._cleanup()
        self._persistent = True

        self._pty = self._new_pty()
        cwd = os.getcwd()
        print(f"[SystemTerminal] 启动持久 PTY cmd.exe (cwd={cwd})")

        # Build an explicit environment block so the child cmd.exe always
        # sees the full PATH — including per-user npm / pip / cargo bins
        # that may be dropped by certain shell configurations or winpty
        # edge-cases (observed after crashes where env inheritance fails).
        env_block = self._build_env_block()
        shell = "cmd.exe" if os.name == "nt" else (
            "/bin/zsh -i" if os.path.exists("/bin/zsh") else "/bin/bash -i"
        )
        self._pty.spawn(shell, env=env_block)
        self._start_reader()

        # Set working directory once the shell is ready
        if os.name == "nt":
            self._pty.write(f"cd /d {cwd}\r\n")
        else:
            self._pty.write(f"cd {shlex.quote(cwd)}\r\n")

    def write_command(self, text: str) -> bool:
        """Write raw *text* to the PTY stdin.

        No line terminator is appended — the caller is responsible
        for including ``\\r`` (Enter) or ``\\r\\n`` when needed.
        This allows per-character TTY input from the xterm.js
        frontend.

        Returns True if the write succeeded.
        """
        if self._pty is None:
            print("[SystemTerminal] write_command: PTY 不存在，尝试重启…")
            self.start_persistent()
            return False
        try:
            self._pty.write(text)
            print(f"[SystemTerminal] write_command: {text!r}")
            return True
        except Exception as exc:
            print(f"[SystemTerminal] write_command 失败: {exc}")
            return False

    def resize(self, cols: int, rows: int) -> None:
        """Update the PTY dimensions to match the xterm.js viewport."""
        if self._pty is not None:
            try:
                self._pty.set_size(cols, rows)
            except Exception as exc:
                print(f"[SystemTerminal] resize 失败: {exc}")

    # ── lifecycle ────────────────────────────────────────────────────

    def terminate(self) -> None:
        """Close the PTY and stop the reader thread."""
        print("[SystemTerminal] 终止 PTY…")
        self._cleanup()

    # ── internals ────────────────────────────────────────────────────

    @staticmethod
    def _build_env_block() -> str:
        """Build a null-separated environment block for winpty.

        Returns the current process environment encoded as
        ``name=value\\0name=value\\0...\\0`` — the format that
        ``CreateProcessW`` and winpty's ``PTY.spawn(env=…)`` expect.

        Explicitly passing the environment (rather than relying on
        ``env=None`` inheritance) avoids edge-cases where winpty
        fails to copy the full PATH — observed on Windows after
        application crashes, where the per-user npm/pip/bin
        directories were lost.
        """
        parts: list[str] = []
        for key, value in os.environ.items():
            parts.append(f"{key}={value}")
        parts.append("")  # trailing null terminator
        return "\0".join(parts)

    @staticmethod
    def _new_pty() -> _WinPTY | _UnixPTY:
        if os.name == "nt":
            return _WinPTY(80, 24)
        return _UnixPTY(80, 24)

    def _start_reader(self) -> None:
        assert self._pty is not None
        self._reader = PtyReaderThread(self._pty)
        self._reader.output_received.connect(self.data_received.emit)
        if self._persistent:
            self._reader.reader_finished.connect(self._on_persistent_finished)
        else:
            self._reader.reader_finished.connect(self._on_oneshot_finished)
        self._reader.start()

    def _on_persistent_finished(self) -> None:
        print("[SystemTerminal] 持久 PTY 退出，自动重启…")
        self.start_persistent()

    def _on_oneshot_finished(self) -> None:
        print("[SystemTerminal] 一次性 PTY 进程退出")
        self.finished.emit(0)

    def _cleanup(self) -> None:
        # Delete PTY first to unblock any pending read() in the reader thread
        if self._pty is not None:
            if isinstance(self._pty, _UnixPTY):
                self._pty.close()
            del self._pty
            self._pty = None
        if self._reader is not None:
            self._reader.stop()
            self._reader.quit()
            self._reader.wait(3000)
            self._reader = None
