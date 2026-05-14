from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtCore import QUrl, pyqtSignal
from PyQt6.QtWebEngineCore import QWebEnginePage
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QVBoxLayout, QWidget

_HTML_PATH = str(Path(__file__).resolve().parent.parent / "web" / "terminal.html")
_INPUT_PREFIX = "KINER_INPUT:"
_RESIZE_PREFIX = "KINER_RESIZE:"


class _TerminalPage(QWebEnginePage):
    """Custom page that intercepts ``console.debug`` messages from JS.

    When the xterm.js frontend calls ``console.debug('KINER_INPUT:…')``
    the prefix is stripped and the raw keystroke is emitted via
    :attr:`key_received`.
    """

    key_received = pyqtSignal(str)
    resize_received = pyqtSignal(int, int)

    def javaScriptConsoleMessage(
        self,
        level: QWebEnginePage.JavaScriptConsoleMessageLevel,
        message: str,
        lineNumber: int,
        sourceID: str,
    ) -> None:
        if message.startswith(_INPUT_PREFIX):
            self.key_received.emit(message[len(_INPUT_PREFIX):])
        elif message.startswith(_RESIZE_PREFIX):
            parts = message[len(_RESIZE_PREFIX):].split(",")
            if len(parts) == 2:
                try:
                    cols = int(parts[0])
                    rows = int(parts[1])
                    self.resize_received.emit(cols, rows)
                except ValueError:
                    pass


class TerminalView(QWidget):
    """Interactive terminal backed by xterm.js inside a QWebEngineView.

    Raw ANSI output from the PTY is forwarded to xterm.js for
    pixel-perfect rendering.  Per-character keyboard input captured
    by xterm.js is sent back to the PTY for a true TTY experience.

    Signals
    -------
    key_received(str)
        Emitted for every keystroke (including backspace and enter)
        captured inside the xterm.js viewport.
    """

    key_received = pyqtSignal(str)
    resize_received = pyqtSignal(int, int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("terminalView")

        # ── web view with custom page ──────────────────────────────
        self._page = _TerminalPage()
        self._page.key_received.connect(self.key_received.emit)
        self._page.resize_received.connect(self.resize_received.emit)

        self._web_view = QWebEngineView()
        self._web_view.setObjectName("terminalWebView")
        self._web_view.setStyleSheet("background-color: #0C0C0C;")
        self._web_view.setPage(self._page)

        # ── load xterm.js frontend ─────────────────────────────────
        self._ready = False
        self._pending: list[str] = []
        self._web_view.loadFinished.connect(self._on_load_finished)
        self._web_view.setUrl(QUrl.fromLocalFile(_HTML_PATH))

        # ── layout ─────────────────────────────────────────────────
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._web_view)

    # ── public API ──────────────────────────────────────────────────

    def append_ansi_text(self, text: str) -> None:
        """Forward raw ANSI *text* to xterm.js for rendering.

        If the page has not finished loading the text is queued and
        flushed once xterm.js is ready.
        """
        if not text:
            return
        if not self._ready:
            self._pending.append(text)
            return
        self._do_append(text)

    # ── internals ───────────────────────────────────────────────────

    def _on_load_finished(self, ok: bool) -> None:
        if not ok:
            return
        self._ready = True
        for chunk in self._pending:
            self._do_append(chunk)
        self._pending.clear()

    def _do_append(self, text: str) -> None:
        escaped = json.dumps(text)
        self._web_view.page().runJavaScript(
            f"writeToTerminal({escaped})"
        )
