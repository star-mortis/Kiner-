from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal

from kiner.agent.llm_provider.base import BaseLLM
from kiner.agent.tools.system_terminal import SystemTerminal
from kiner.config.prompts import EXECUTOR_PROMPT, REFINER_PROMPT


class RefinerWorker(QThread):
    """Offload refinement to a background thread so the UI stays responsive."""

    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(
        self,
        raw_text: str,
        llm_client: BaseLLM,
        parent: QThread | None = None,
        *,
        system_prompt: str = "",
    ) -> None:
        super().__init__(parent)
        self._raw_text = raw_text
        self._llm_client = llm_client
        self._system_prompt = system_prompt

    def run(self) -> None:
        try:
            prompt = self._system_prompt or REFINER_PROMPT
            print(f"[RefinerWorker] 输入: {self._raw_text}")
            print("[RefinerWorker] 正在向网络发送请求...")
            result = self._llm_client.generate(
                prompt=self._raw_text,
                system_prompt=prompt,
            )
            print(f"[RefinerWorker] DeepSeek 原始输出: {result}")
            self.finished.emit(result)
        except Exception as exc:
            print(f"[RefinerWorker] 发生致命错误: {exc}")
            self.error.emit(str(exc))

    def cancel(self) -> None:
        """Forcefully terminate the worker thread (e.g. on Esc)."""
        self.terminate()
        self.wait(1000)


class ExecutorWorker(QThread):
    """Stream LLM chunks from a background thread so the UI stays responsive."""

    output_ready = pyqtSignal(str)
    task_started = pyqtSignal()
    task_finished = pyqtSignal(str)

    def __init__(
        self,
        command: str,
        llm_client: BaseLLM,
        parent: QThread | None = None,
        *,
        system_prompt: str = "",
    ) -> None:
        super().__init__(parent)
        self._command = command.strip()
        self._llm_client = llm_client
        self._system_prompt = system_prompt

    def run(self) -> None:
        self.task_started.emit()
        try:
            prompt = self._system_prompt or EXECUTOR_PROMPT
            for chunk in self._llm_client.generate_stream(
                prompt=self._command,
                system_prompt=prompt,
            ):
                if chunk:  # skip empty / whitespace-only junk
                    self.output_ready.emit(chunk)
            self.task_finished.emit("ok")
        except Exception as exc:
            self.task_finished.emit(str(exc))


class ShellWorker(QThread):
    """Execute a shell command in a background thread via :class:`SystemTerminal`.

    The terminal is created inside ``run()`` so ``QProcess`` lives in the
    worker thread and all signal wiring stays local.
    """

    output_ready = pyqtSignal(str)
    task_started = pyqtSignal()
    task_finished = pyqtSignal(str)

    def __init__(
        self,
        command: str,
        parent: QThread | None = None,
    ) -> None:
        super().__init__(parent)
        self._command = command.strip()

    def run(self) -> None:
        self.task_started.emit()

        def _on_done(exit_code: int) -> None:
            status = "ok" if exit_code == 0 else f"exit_code={exit_code}"
            self.task_finished.emit(status)
            self.quit()

        try:
            terminal = SystemTerminal()
            terminal.data_received.connect(self.output_ready.emit)
            terminal.finished.connect(_on_done)
            terminal.execute(self._command)
            self.exec()
        except Exception as exc:
            self.task_finished.emit(str(exc))
