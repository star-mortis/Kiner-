from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal

from kiner.agent.llm_provider.base import BaseLLM
from kiner.agent.tools.system_terminal import SystemTerminal
from kiner.config.prompts import DISTILLER_PROMPT, EXECUTOR_PROMPT, PROCESSOR_PROMPT


class DistillerWorker(QThread):
    """Pure distillation in a background thread — no skill mode, no code, no advice."""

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
            prompt = self._system_prompt or DISTILLER_PROMPT
            print(f"[DistillerWorker] 输入: {self._raw_text}")
            print("[DistillerWorker] 正在蒸馏...")
            result = self._llm_client.generate(
                prompt=self._raw_text,
                system_prompt=prompt,
            )
            print(f"[DistillerWorker] 蒸馏结果: {result}")
            self.finished.emit(result)
        except Exception as exc:
            print(f"[DistillerWorker] 错误: {exc}")
            self.error.emit(str(exc))

    def cancel(self) -> None:
        self.terminate()
        self.wait(1000)


class ProcessorWorker(QThread):
    """Process distilled intent through a skill mode — streams output to buffer."""

    output_ready = pyqtSignal(str)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(
        self,
        distilled_text: str,
        llm_client: BaseLLM,
        parent: QThread | None = None,
        *,
        system_prompt: str = "",
    ) -> None:
        super().__init__(parent)
        self._distilled_text = distilled_text
        self._llm_client = llm_client
        self._system_prompt = system_prompt

    def run(self) -> None:
        try:
            prompt = self._system_prompt or PROCESSOR_PROMPT
            print(f"[ProcessorWorker] 输入意图: {self._distilled_text[:100]}...")
            for chunk in self._llm_client.generate_stream(
                prompt=self._distilled_text,
                system_prompt=prompt,
            ):
                if chunk:
                    self.output_ready.emit(chunk)
            self.finished.emit("ok")
        except Exception as exc:
            print(f"[ProcessorWorker] 错误: {exc}")
            self.error.emit(str(exc))

    def cancel(self) -> None:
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
                if chunk:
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
        self._terminal: SystemTerminal | None = None

    def run(self) -> None:
        self.task_started.emit()

        def _on_done(exit_code: int) -> None:
            status = "ok" if exit_code == 0 else f"exit_code={exit_code}"
            self.task_finished.emit(status)
            self.quit()

        try:
            self._terminal = SystemTerminal()
            self._terminal.data_received.connect(self.output_ready.emit)
            self._terminal.finished.connect(_on_done)
            self._terminal.execute(self._command)
            self.exec()
        except Exception as exc:
            self.task_finished.emit(str(exc))

    def cancel(self) -> None:
        """Terminate the underlying PTY and quit the event loop."""
        if self._terminal is not None:
            self._terminal.terminate()
        self.quit()
        self.wait(3000)
