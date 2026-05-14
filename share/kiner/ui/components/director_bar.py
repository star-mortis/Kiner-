from PyQt6.QtCore import QPoint, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtWidgets import QWidget


class DirectorBar(QWidget):
    """Gesture command bar — long-press + drag to dispatch directional commands.

    Press and hold for 300ms to enter director mode, then drag left or right.
    On release, a ``dispatch_triggered`` signal fires with ``'left'`` or ``'right'``
    based on the horizontal displacement from the press point.
    """

    LONG_PRESS_MS = 300

    drawing_started = pyqtSignal(QPoint)
    drawing_updated = pyqtSignal(QPoint)
    drawing_ended = pyqtSignal()
    dispatch_triggered = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(8)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            "DirectorBar { background: #18181B; border-top: 1px solid #27272A; }"
            "DirectorBar:hover { background: #27272A; }"
        )

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._enter_director_mode)

        self._director_mode = False
        self._press_pos = QPoint()
        self._press_global = QPoint()

    # ── internal slots ──────────────────────────────────────────────

    def _enter_director_mode(self) -> None:
        self._director_mode = True
        self.setCursor(Qt.CursorShape.SizeHorCursor)
        self.setStyleSheet(
            "DirectorBar { background: #3F3F46; border-top: 1px solid #10B981; }"
        )
        self.grabMouse()
        self.drawing_started.emit(self._press_global)

    def _exit_director_mode(self) -> None:
        self._director_mode = False
        self.releaseMouse()
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            "DirectorBar { background: #18181B; border-top: 1px solid #27272A; }"
            "DirectorBar:hover { background: #27272A; }"
        )

    # ── mouse events ────────────────────────────────────────────────

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_pos = event.position().toPoint()
            self._press_global = event.globalPosition().toPoint()
            self._timer.start(self.LONG_PRESS_MS)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._director_mode:
            self.drawing_updated.emit(event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return

        if self._timer.isActive():
            self._timer.stop()
            return

        if self._director_mode:
            dx = event.position().toPoint().x() - self._press_pos.x()
            direction = "right" if dx >= 0 else "left"
            self._exit_director_mode()
            self.dispatch_triggered.emit(direction)
            self.drawing_ended.emit()
