from __future__ import annotations

import math

from PyQt6.QtCore import (
    QEvent, QObject, QPoint, QPointF, QRectF,
    QSequentialAnimationGroup, QTimer, Qt, QVariantAnimation, pyqtSignal,
)
from PyQt6.QtGui import QBrush, QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import (
    QGraphicsDropShadowEffect,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QSplitter,
    QSplitterHandle,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from kiner.agent.llm_provider.deepseek import DeepSeekProvider
from kiner.agent.tools.system_terminal import SystemTerminal
from kiner.config.prompts import DISTILLER_PROMPT, PROCESSOR_PROMPT, build_system_prompt
from kiner.core.workers import DistillerWorker, ProcessorWorker, ShellWorker
from kiner.ui.components.director_bar import DirectorBar
from kiner.ui.components.skill_slot import SkillSlotPanel
from kiner.ui.components.terminal_view import TerminalView

_ARROW_SIZE = 12.0
_DOT_SPACING = 20.0
_DOT_RADIUS = 3.0
_GREEN = QColor("#10B981")
_BLUE = QColor("#3B82F6")


# ── gesture overlay ────────────────────────────────────────────────────

class _GestureOverlay(QWidget):
    """Permanent overlay: emitter core, force field, and gesture arrow.

    Always paints the emitter core (breathing) and force field ring.
    Drag visualisation (dashed line, dots, arrowhead) only during gesture.
    """

    _BREATH_TICK_MS = 50
    _REST_SPEED = 0.06
    _ACTIVE_SPEED = 0.18
    _REST_ALPHA_MIN = 80
    _REST_ALPHA_MAX = 120
    _ACTIVE_ALPHA_MIN = 200
    _ACTIVE_ALPHA_MAX = 255
    _EMITTER_OUTER_R = 10.0
    _EMITTER_INNER_R = 5.0

    def __init__(
        self,
        parent: QWidget,
        input_line: QLineEdit,
        splitter: QSplitter,
        director_bar: QWidget,
        left_wrapper: QWidget,
        right_wrapper: QWidget,
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        self._input_line = input_line
        self._splitter = splitter
        self._director_bar = director_bar
        self._left_wrapper = left_wrapper
        self._right_wrapper = right_wrapper

        # ── drag state ────────────────────────────────────────────
        self._drag_active = False
        self._drag_start = QPoint()
        self._drag_end = QPoint()
        self._drag_direction = "left"

        # ── mode / focus ──────────────────────────────────────────
        self._mode = "left"
        self._input_focused = False

        # ── breathing timer ───────────────────────────────────────
        self._breath_angle = 0.0
        self._breath_timer = QTimer(self)
        self._breath_timer.setInterval(self._BREATH_TICK_MS)
        self._breath_timer.timeout.connect(self._breathe)
        self._breath_timer.start()

    # ── public API ────────────────────────────────────────────────

    def set_mode(self, mode: str) -> None:
        self._mode = mode
        self.update()

    def set_input_focused(self, focused: bool) -> None:
        self._input_focused = focused
        self.update()

    def show_gesture(self, start: QPoint, end: QPoint, direction: str) -> None:
        self._drag_active = True
        self._drag_start = start
        self._drag_end = end
        self._drag_direction = direction
        self.update()

    def hide_gesture(self) -> None:
        self._drag_active = False
        self.update()

    # ── breathing ─────────────────────────────────────────────────

    def _breath_is_active(self) -> bool:
        return self._input_focused or self._drag_active

    def _breathe(self) -> None:
        speed = self._ACTIVE_SPEED if self._breath_is_active() else self._REST_SPEED
        self._breath_angle += speed
        self.update()

    def _current_alpha(self) -> int:
        t = (math.sin(self._breath_angle) + 1.0) / 2.0
        if self._breath_is_active():
            return int(self._ACTIVE_ALPHA_MIN + (self._ACTIVE_ALPHA_MAX - self._ACTIVE_ALPHA_MIN) * t)
        return int(self._REST_ALPHA_MIN + (self._REST_ALPHA_MAX - self._REST_ALPHA_MIN) * t)

    def _emitter_color(self) -> QColor:
        return _GREEN if self._mode == "left" else _BLUE

    # ── unified coordinate mapping ───────────────────────────────

    def get_mapped_rect(self, widget: QWidget) -> QRectF:
        w, h = widget.width(), widget.height()
        tl = self.mapFromGlobal(widget.mapToGlobal(QPointF(0, 0)))
        br = self.mapFromGlobal(widget.mapToGlobal(QPointF(w, h)))
        return QRectF(tl, br)

    # ── geometry helpers ──────────────────────────────────────────

    def _emitter_position(self) -> QPointF:
        r = self.get_mapped_rect(self._input_line)
        cx = r.center().x()
        cy = r.top() - 26.0
        return QPointF(cx, cy)

    def _input_zone_rect(self) -> QRectF:
        db = self.get_mapped_rect(self._director_bar)
        il = self.get_mapped_rect(self._input_line)
        return db.united(il).adjusted(-8, -5, 8, 5)

    def get_dynamic_midline_x(self) -> int:
        """Splitter is forced to 50/50 — midline is always overlay half-width."""
        return self.width() // 2

    # ── paint ─────────────────────────────────────────────────────

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        self._paint_input_zone_force_field(painter)
        self._paint_emitter(painter)

        if self._drag_active:
            self._paint_drag(painter)

    def _paint_input_zone_force_field(self, painter: QPainter) -> None:
        rect = self._input_zone_rect()
        if rect.isEmpty():
            return
        color = self._emitter_color()
        glow = QColor(color.red(), color.green(), color.blue(), 50)
        painter.setPen(QPen(glow, 1.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 10.0, 10.0)

    def _paint_emitter(self, painter: QPainter) -> None:
        pos = self._emitter_position()
        color = self._emitter_color()
        alpha = self._current_alpha()

        painter.setPen(Qt.PenStyle.NoPen)

        outer = QColor(color.red(), color.green(), color.blue(), alpha // 3)
        painter.setBrush(QBrush(outer))
        painter.drawEllipse(pos, self._EMITTER_OUTER_R, self._EMITTER_OUTER_R)

        inner = QColor(color.red(), color.green(), color.blue(), alpha)
        painter.setBrush(QBrush(inner))
        painter.drawEllipse(pos, self._EMITTER_INNER_R, self._EMITTER_INNER_R)

    def _paint_drag(self, painter: QPainter) -> None:
        is_left = self._drag_direction == "left"
        color = _GREEN if is_left else _BLUE

        start_f = QPointF(self._drag_start)
        end_f = QPointF(self._drag_end)

        pen = QPen(color, 2, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawLine(start_f, end_f)

        dx = end_f.x() - start_f.x()
        dy = end_f.y() - start_f.y()
        length = (dx * dx + dy * dy) ** 0.5
        if length < 1:
            return

        ux = dx / length
        uy = dy / length

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        num_dots = int(length / _DOT_SPACING)
        for i in range(1, num_dots + 1):
            t = i * _DOT_SPACING / length
            dot_x = start_f.x() + dx * t
            dot_y = start_f.y() + dy * t
            painter.drawEllipse(
                QPointF(dot_x, dot_y), _DOT_RADIUS, _DOT_RADIUS,
            )

        emitter_color = _GREEN if is_left else _BLUE
        painter.setPen(Qt.PenStyle.NoPen)
        glow_color = QColor(
            emitter_color.red(), emitter_color.green(),
            emitter_color.blue(), 100,
        )
        painter.setBrush(QBrush(glow_color))
        painter.drawEllipse(start_f, 7, 7)
        painter.setBrush(QBrush(emitter_color))
        painter.drawEllipse(start_f, 3, 3)

        half = _ARROW_SIZE * 0.45
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        arrow = QPolygonF([
            end_f,
            QPointF(
                end_f.x() - ux * _ARROW_SIZE + uy * half,
                end_f.y() - uy * _ARROW_SIZE - ux * half,
            ),
            QPointF(
                end_f.x() - ux * _ARROW_SIZE - uy * half,
                end_f.y() - uy * _ARROW_SIZE + ux * half,
            ),
        ])
        painter.drawPolygon(arrow)


# ── custom splitter ────────────────────────────────────────────────────

_HANDLE_WIDTH = 64


class _CustomSplitterHandle(QSplitterHandle):
    """Minimal splitter handle — background and edge separators only.

    The send button is now a floating QPushButton overlay positioned
    by MainWindow, avoiding the clipping that occurred when painting
    inside the handle.
    """

    def __init__(
        self,
        orientation: Qt.Orientation,
        parent: QSplitter | None = None,
    ) -> None:
        super().__init__(orientation, parent)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.fillRect(self.rect(), QColor("#18181B"))

        painter.setPen(QPen(QColor("#27272A"), 1))
        painter.drawLine(0, 0, 0, self.height())
        painter.drawLine(self.width() - 1, 0, self.width() - 1, self.height())


class _CustomSplitter(QSplitter):
    """QSplitter that uses :class:`_CustomSplitterHandle` for the send button."""

    def createHandle(self) -> QSplitterHandle:  # noqa: N802
        return _CustomSplitterHandle(self.orientation(), self)


# ── main window ───────────────────────────────────────────────────────

class MainWindow(QMainWindow):

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Kiner")
        self.resize(1100, 720)

        central = QWidget()
        self.setCentralWidget(central)

        # ── splitter: intent buffer | terminal ──────────────────
        self.distiller_area = QTextEdit()
        self.distiller_area.setReadOnly(False)
        self.distiller_area.setPlaceholderText(
            "意图缓冲区 — 输入蒸馏后将展示结构化意图，点 ⚡ 用技能槽处理，再点 ▶ 执行"
        )

        self._terminal = TerminalView()

        # ── wrappers: provide 20px margin for glow to render ────
        self.left_wrapper = QWidget()
        self.left_wrapper.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        left_inner = QVBoxLayout(self.left_wrapper)
        left_inner.setContentsMargins(20, 20, 20, 20)
        left_inner.setSpacing(8)
        left_inner.addWidget(self.distiller_area, 2)
        self._synapse = SkillSlotPanel()
        self._synapse_mode = self._synapse.current_skill
        self._synapse.mode_changed.connect(self._on_skill_changed)
        left_inner.addWidget(self._synapse, 1)

        self.right_wrapper = QWidget()
        self.right_wrapper.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        right_inner = QVBoxLayout(self.right_wrapper)
        right_inner.setContentsMargins(20, 20, 20, 20)
        right_inner.addWidget(self._terminal)

        self._splitter = _CustomSplitter(Qt.Orientation.Horizontal)
        self._splitter.addWidget(self.left_wrapper)
        self._splitter.addWidget(self.right_wrapper)
        self._splitter.setStretchFactor(0, 1)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setHandleWidth(_HANDLE_WIDTH)

        # ── persistent system terminal ──────────────────────────
        self._sys_terminal = SystemTerminal(self)
        self._sys_terminal.data_received.connect(self._terminal.append_ansi_text)
        self._sys_terminal.start_persistent()

        # ── floating send button (absolute-positioned overlay) ──
        self._send_btn = QPushButton("▶", central)
        self._send_btn.setFixedSize(40, 40)
        self._send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._send_btn.setStyleSheet("""
            QPushButton {
                background-color: #10B981;
                color: #FFFFFF;
                border: 2px solid #059669;
                border-radius: 20px;
                font-family: "Consolas";
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #34D399;
                border: 2px solid #6EE7B7;
            }
            QPushButton:pressed {
                background-color: #059669;
            }
        """)

        self._mode_label = QLabel("蒸馏→处理→执行", central)
        self._mode_label.setStyleSheet(
            "QLabel { color: #71717A; font-family: \"Microsoft YaHei\";"
            " font-size: 11px; background: transparent; }"
        )
        self._mode_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._mode_label.setFixedWidth(120)

        # ── splitter send button → terminal ─────────────────────
        self._send_btn.clicked.connect(self._on_send_to_terminal)
        self._splitter.splitterMoved.connect(self._update_floating_button)

        # ── terminal per-char input → persistent PTY ────────────
        self._terminal.key_received.connect(self._sys_terminal.write_command)
        # ── terminal resize → PTY size sync ──────────────────────
        self._terminal.resize_received.connect(self._sys_terminal.resize)

        # ── bottom bar ──────────────────────────────────────────
        self._director_bar = DirectorBar()

        self._input_line = QLineEdit()
        self._input_line.setPlaceholderText(
            "在此输入原始需求，回车或左滑蒸馏至左侧缓冲区…"
        )

        # ── overlay (created after all referenced widgets exist) ──
        self._overlay = _GestureOverlay(
            central, self._input_line, self._splitter, self._director_bar,
            self.left_wrapper, self.right_wrapper,
        )

        # ── event filter for focus tracking ───────────────────────
        self._input_line.installEventFilter(self)

        # ── assembly ─────────────────────────────────────────────
        layout = QVBoxLayout(central)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)
        layout.addWidget(self._splitter, 1)
        layout.addWidget(self._director_bar)
        layout.addWidget(self._input_line)

        self.setStyleSheet("""
            QMainWindow { background-color: #18181B; }
            QWidget { color: #D4D4D8; font-family: "Segoe UI", "Microsoft YaHei", sans-serif; }
            QTextEdit {
                background-color: #27272A; color: #D4D4D8;
                border: 1px solid #3F3F46; border-radius: 8px;
                padding: 10px; font-family: "Consolas", "Cascadia Code", monospace;
                font-size: 11pt; selection-background-color: #10B981;
            }
            QTextEdit:focus { border: 1px solid #10B981; }
            QLineEdit {
                background-color: #27272A; color: #D4D4D8;
                border: 1px solid #3F3F46; border-radius: 20px;
                padding: 8px 16px; font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
                font-size: 11pt; selection-background-color: #10B981;
            }
            QLineEdit:focus { border: 1px solid #10B981; background-color: #18181B; }
            QSplitter::handle {
                background-color: #18181B; border: none;
            }
            QSplitter::handle:hover { background-color: #27272A; }
            QScrollBar:vertical {
                background: #18181B; width: 8px; margin: 0;
            }
            QScrollBar::handle:vertical {
                background: #3F3F46; border-radius: 4px; min-height: 30px;
            }
            QScrollBar::handle:vertical:hover { background: #10B981; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar:horizontal {
                background: #18181B; height: 8px; margin: 0;
            }
            QScrollBar::handle:horizontal {
                background: #3F3F46; border-radius: 4px; min-width: 30px;
            }
            QScrollBar::handle:horizontal:hover { background: #10B981; }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
        """)

        # ── raise overlay above layout children ──────────────────
        self._send_btn.raise_()
        self._mode_label.raise_()
        self._overlay.raise_()

        # ── signals ──────────────────────────────────────────────
        self._director_bar.drawing_started.connect(self._on_drawing_started)
        self._director_bar.drawing_updated.connect(self._on_drawing_updated)
        self._director_bar.drawing_ended.connect(self._on_drawing_ended)
        self._director_bar.dispatch_triggered.connect(self._on_dispatch)

        self._input_line.returnPressed.connect(self._on_input_submit)

        self._mode: str = "distill_exec"  # "distill_exec" | "direct_exec"
        self._press_point = QPoint()
        self._worker: DistillerWorker | ProcessorWorker | ShellWorker | None = None
        self._executing = False
        self._distilled = False

        # ── focus / glow / breath system ────────────────────────
        # focus zones: 0 = distiller, 1 = terminal, 2 = input
        self._focus_zone = 2  # start at input line

        # Left shadow (distiller — green breath)
        self._left_shadow = QGraphicsDropShadowEffect()
        self._left_shadow.setBlurRadius(15)
        self._left_shadow.setColor(QColor("#10B981"))
        self._left_shadow.setOffset(0, 0)

        l_in = QVariantAnimation(self)
        l_in.setDuration(800)
        l_in.setStartValue(15.0)
        l_in.setEndValue(40.0)
        l_in.valueChanged.connect(self._update_left_glow)
        l_out = QVariantAnimation(self)
        l_out.setDuration(800)
        l_out.setStartValue(40.0)
        l_out.setEndValue(15.0)
        l_out.valueChanged.connect(self._update_left_glow)
        self._left_breath = QSequentialAnimationGroup()
        self._left_breath.addAnimation(l_in)
        self._left_breath.addAnimation(l_out)
        self._left_breath.setLoopCount(-1)

        # Right shadow (terminal — blue breath)
        self._right_shadow = QGraphicsDropShadowEffect()
        self._right_shadow.setBlurRadius(15)
        self._right_shadow.setColor(QColor("#3B82F6"))
        self._right_shadow.setOffset(0, 0)

        r_in = QVariantAnimation(self)
        r_in.setDuration(800)
        r_in.setStartValue(15.0)
        r_in.setEndValue(40.0)
        r_in.valueChanged.connect(self._update_right_glow)
        r_out = QVariantAnimation(self)
        r_out.setDuration(800)
        r_out.setStartValue(40.0)
        r_out.setEndValue(15.0)
        r_out.valueChanged.connect(self._update_right_glow)
        self._right_breath = QSequentialAnimationGroup()
        self._right_breath.addAnimation(r_in)
        self._right_breath.addAnimation(r_out)
        self._right_breath.setLoopCount(-1)

        self._apply_focus_glow()
        self._update_input_bar_style("left")

    # ── resize ──────────────────────────────────────────────────

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        half = self.width() // 2
        self._splitter.setSizes([half, half])
        if self.centralWidget():
            self._overlay.setGeometry(self.centralWidget().rect())
        self._update_floating_button()

    def _update_floating_button(self) -> None:
        """Reposition the send button and mode label to track the splitter handle."""
        handle = self._splitter.handle(1)
        central = self.centralWidget()
        if handle is None or central is None:
            return
        hc = handle.mapTo(central, QPoint(handle.width() // 2, handle.height() // 2))
        self._send_btn.move(hc.x() - 20, hc.y() - 32)
        self._mode_label.move(hc.x() - 60, hc.y() + 16)

    # ── glow update helpers (setBlurRadius + force wrapper repaint)

    def _update_left_glow(self, radius: float) -> None:
        self._left_shadow.setBlurRadius(radius)
        self.left_wrapper.update()

    def _update_right_glow(self, radius: float) -> None:
        self._right_shadow.setBlurRadius(radius)
        self.right_wrapper.update()

    # ── input bar dynamic style ─────────────────────────────────

    def _update_input_bar_style(self, target: str) -> None:
        """Dynamically restyle the input bar to show the current target.

        ``target`` is ``'left'`` (AI distiller) or ``'right'`` (terminal).
        """
        if target == "left":
            self._input_line.setPlaceholderText(
                "🎯 [目标: 左侧 AI 蒸馏] 在此输入你的架构意图…"
            )
            self._input_line.setStyleSheet("""
                QLineEdit {
                    background-color: #1A2E25;
                    border: 2px solid #10B981;
                    border-radius: 20px;
                    padding: 8px 16px;
                    color: #FFFFFF;
                    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
                    font-size: 11pt;
                    selection-background-color: #10B981;
                }
            """)
        else:
            self._input_line.setPlaceholderText(
                "⚡ [目标: 右侧底层终端] 在此输入系统命令…"
            )
            self._input_line.setStyleSheet("""
                QLineEdit {
                    background-color: #1E293B;
                    border: 2px solid #3B82F6;
                    border-radius: 20px;
                    padding: 8px 16px;
                    color: #FFFFFF;
                    font-family: "Segoe UI", "Microsoft YaHei", sans-serif;
                    font-size: 11pt;
                    selection-background-color: #3B82F6;
                }
            """)

    # ── focus / glow / breath ────────────────────────────────────

    _FOCUS_COLORS = {
        0: QColor("#3B82F6"),   # distiller — 蓝色荧光
        1: QColor("#10B981"),   # terminal — 翠绿荧光
        2: QColor("#F59E0B"),   # input   — 琥珀荧光
    }

    _FOCUS_WIDGETS: dict[int, str] = {
        0: "distiller_area",
        1: "_terminal",
        2: "_input_line",
    }

    def _focus_widget(self, zone: int) -> QWidget | None:
        name = self._FOCUS_WIDGETS.get(zone)
        return getattr(self, name, None) if name else None

    def _cycle_focus(self, delta: int) -> None:
        self._focus_zone = (self._focus_zone + delta) % 3
        self._apply_focus_glow()
        if self._focus_zone == 0:
            self._update_input_bar_style("left")
        elif self._focus_zone == 1:
            self._update_input_bar_style("right")
        else:
            target = "left" if self._mode == "distill_exec" else "right"
            self._update_input_bar_style(target)

    # ── send button state ─────────────────────────────────────────

    def _update_send_button(self) -> None:
        """Style the send button to indicate its current function.

        Amber ⚡ = process distilled intent.  Green ▶ = execute to terminal.
        """
        if self._mode == "distill_exec" and self._distilled:
            self._send_btn.setText("⚡")
            self._send_btn.setStyleSheet("""
                QPushButton {
                    background-color: #D97706;
                    color: #FFFFFF;
                    border: 2px solid #B45309;
                    border-radius: 20px;
                    font-family: "Consolas";
                    font-size: 14px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #F59E0B;
                    border: 2px solid #FCD34D;
                }
                QPushButton:pressed {
                    background-color: #B45309;
                }
            """)
        else:
            self._send_btn.setText("▶")
            self._send_btn.setStyleSheet("""
                QPushButton {
                    background-color: #10B981;
                    color: #FFFFFF;
                    border: 2px solid #059669;
                    border-radius: 20px;
                    font-family: "Consolas";
                    font-size: 14px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #34D399;
                    border: 2px solid #6EE7B7;
                }
                QPushButton:pressed {
                    background-color: #059669;
                }
            """)

    def _apply_focus_glow(self) -> None:
        # clear all existing effects
        for z in range(3):
            w = self._focus_widget(z)
            if w is not None and not self._executing:
                w.setGraphicsEffect(None)
        self.left_wrapper.update()
        self.right_wrapper.update()

        if self._executing:
            return  # breathing takes over during execution

        target = self._focus_widget(self._focus_zone)
        if target is None:
            return
        color = self._FOCUS_COLORS.get(self._focus_zone, QColor("#10B981"))
        effect = QGraphicsDropShadowEffect()
        effect.setBlurRadius(20)
        effect.setColor(color)
        effect.setOffset(0, 0)
        target.setGraphicsEffect(effect)
        target.setFocus()
        self.left_wrapper.update()
        self.right_wrapper.update()

    def _start_breathing(self) -> None:
        """Attach breathing shadow effects to both panels and start animation."""
        # clear focus glow
        for z in range(3):
            w = self._focus_widget(z)
            if w is not None:
                w.setGraphicsEffect(None)
        self.distiller_area.setGraphicsEffect(self._left_shadow)
        self._terminal.setGraphicsEffect(self._right_shadow)
        self.left_wrapper.update()
        self.right_wrapper.update()
        self._left_breath.start()
        self._right_breath.start()

    def _stop_breathing(self) -> None:
        """Stop breathing, remove effects, restore focus glow."""
        self._left_breath.stop()
        self._right_breath.stop()
        self.distiller_area.setGraphicsEffect(None)
        self._terminal.setGraphicsEffect(None)
        self.left_wrapper.update()
        self.right_wrapper.update()
        self._apply_focus_glow()

    # ── event filter (input line focus → overlay) ──────────────────

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if obj is self._input_line:
            if event.type() == QEvent.Type.FocusIn:
                self._overlay.set_input_focused(True)
            elif event.type() == QEvent.Type.FocusOut:
                self._overlay.set_input_focused(False)
        return super().eventFilter(obj, event)

    # ── keyboard ─────────────────────────────────────────────────

    def keyPressEvent(self, event) -> None:  # noqa: N802
        key = event.key()

        # Esc — cancel running worker
        if key == Qt.Key.Key_Escape:
            if self._worker is not None and self._worker.isRunning():
                try:
                    self._worker.cancel()
                except AttributeError:
                    print("[MainWindow] Worker has no cancel(), using terminate+quit")
                    self._worker.terminate()
                    self._worker.wait(1000)
                self._cleanup_worker()
            self._distilled = False
            self._executing = False
            self._input_line.setReadOnly(False)
            self._update_send_button()
            self._stop_breathing()
            return

        # Ctrl+Right / Ctrl+Down — cycle focus forward
        if key in (Qt.Key.Key_Right, Qt.Key.Key_Down) \
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._cycle_focus(1)
            return

        # Ctrl+Left / Ctrl+Up — cycle focus backward
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Up) \
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._cycle_focus(-1)
            return

        super().keyPressEvent(event)

    # ── gesture drawing ─────────────────────────────────────────

    def _on_drawing_started(self, global_pos: QPoint) -> None:
        self._press_point = self._overlay.mapFromGlobal(global_pos)
        self._overlay.set_input_focused(True)

    def _on_drawing_updated(self, global_pos: QPoint) -> None:
        mapped = self._overlay.mapFromGlobal(global_pos)
        boundary = self._overlay.get_dynamic_midline_x()
        direction = "right" if mapped.x() >= boundary else "left"
        self._overlay.show_gesture(self._press_point, mapped, direction)

    def _on_drawing_ended(self) -> None:
        self._overlay.hide_gesture()
        self._overlay.set_input_focused(self._input_line.hasFocus())
        if self._executing:
            self._director_bar.setStyleSheet(
                "DirectorBar { background: #065F46; border-top: 1px solid #10B981; }"
            )

    # ── worker cleanup ──────────────────────────────────────────

    def _cleanup_worker(self) -> None:
        if self._worker is None:
            return
        try:
            self._worker.disconnect()
        except TypeError:
            pass
        self._worker = None

    # ── dispatch bus (gesture toggles mode) ───────────────────────
    #
    #   Drag left  → distill_exec (输入→蒸馏→执行)
    #   Drag right → direct_exec (输入→执行)
    #

    def _on_dispatch(self, direction: str) -> None:
        # Mode switching is always allowed — it doesn't interfere with
        # running workers.  The _executing flag only gates the input bar
        # and send button in distill_exec mode (to avoid double-processing).
        if direction == "left":
            self._mode = "distill_exec"
        else:
            self._mode = "direct_exec"

        self._distilled = False

        if self._mode == "distill_exec":
            self._mode_label.setText("蒸馏→处理→执行")
            self._update_input_bar_style("left")
            self._overlay.set_mode("left")
        else:
            self._mode_label.setText("输入→执行")
            self._update_input_bar_style("right")
            self._overlay.set_mode("right")

        self._update_send_button()

    def _on_skill_changed(self, key: str) -> None:
        self._synapse_mode = key

    # ── distiller callbacks (phase 1: pure distillation) ─────────

    def _on_distiller_finished(self, result: str) -> None:
        clean = result.strip()
        if not clean:
            clean = "[蒸馏失败] 模型返回空内容"
        self.distiller_area.setPlainText(clean)
        self._distilled = True
        self._update_send_button()
        self._cleanup_worker()

    def _on_distiller_error(self, message: str) -> None:
        self.distiller_area.setPlainText(f"[蒸馏失败] {message}")
        self._cleanup_worker()

    # ── processor callbacks (phase 2: skill-mode processing) ──────

    def _on_processor_chunk(self, chunk: str) -> None:
        cursor = self.distiller_area.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(chunk)
        sb = self.distiller_area.verticalScrollBar()
        if sb:
            sb.setValue(sb.maximum())

    def _on_processor_finished(self, status: str) -> None:
        self._distilled = False
        self._update_send_button()
        self._stop_breathing()
        self._executing = False
        self._input_line.setReadOnly(False)
        self._director_bar.setStyleSheet(
            "DirectorBar { background: #18181B; border-top: 1px solid #27272A; }"
            "DirectorBar:hover { background: #27272A; }"
        )
        self._cleanup_worker()
        if status != "ok":
            cursor = self.distiller_area.textCursor()
            cursor.movePosition(cursor.MoveOperation.End)
            cursor.insertText(f"\n\n[处理错误] {status}")

    def _on_processor_error(self, message: str) -> None:
        self.distiller_area.setPlainText(f"[处理失败] {message}")
        self._distilled = False
        self._update_send_button()
        self._stop_breathing()
        self._executing = False
        self._input_line.setReadOnly(False)
        self._cleanup_worker()

    # ── send button → process or execute ─────────────────────────

    def _on_send_to_terminal(self) -> None:
        # direct_exec always works — it just writes to the persistent PTY
        if self._mode == "direct_exec":
            text = self._input_line.text().strip()
            if not text:
                return
            self._input_line.clear()
            ok = self._sys_terminal.write_command(text + "\r\n")
            if not ok:
                self._terminal.append_ansi_text(
                    "\033[31m[错误] CMD 进程异常，已尝试重启\033[0m\r\n"
                )
            return

        # distill_exec mode — guard against double-processing
        if self._executing:
            print("[MainWindow] 发送按钮被阻塞 — _executing=True (等待当前任务完成)")
            return

        text = self.distiller_area.toPlainText().strip()
        if not text:
            return

        if self._distilled:
            self._run_processor(text)
        else:
            ok = self._sys_terminal.write_command(text + "\r\n")
            if not ok:
                self._terminal.append_ansi_text(
                    "\033[31m[错误] CMD 进程异常，已尝试重启\033[0m\r\n"
                )

    def _run_processor(self, distilled_text: str) -> None:
        """Phase 2: run distilled intent through the current skill mode."""
        self._executing = True
        self._input_line.setReadOnly(True)
        self._director_bar.setStyleSheet(
            "DirectorBar { background: #065F46; border-top: 1px solid #10B981; }"
        )
        self._start_breathing()

        self.distiller_area.clear()

        self._cleanup_worker()
        combined = build_system_prompt(self._synapse_mode, PROCESSOR_PROMPT)
        self._worker = ProcessorWorker(
            distilled_text, DeepSeekProvider(),
            system_prompt=combined,
        )
        self._worker.output_ready.connect(self._on_processor_chunk)
        self._worker.finished.connect(self._on_processor_finished)
        self._worker.error.connect(self._on_processor_error)
        self._worker.start()

    # ── shell worker feedback ───────────────────────────────────

    def _on_execution_started(self) -> None:
        self._executing = True
        self._input_line.setReadOnly(True)
        self._director_bar.setStyleSheet(
            "DirectorBar { background: #065F46; border-top: 1px solid #10B981; }"
        )
        self._start_breathing()

    def _on_execution_finished(self, status: str) -> None:
        self._executing = False
        self._input_line.setReadOnly(False)
        self._director_bar.setStyleSheet(
            "DirectorBar { background: #18181B; border-top: 1px solid #27272A; }"
            "DirectorBar:hover { background: #27272A; }"
        )
        self._stop_breathing()

    # ── quick input (Enter key) ─────────────────────────────────
    #
    #   $<cmd>       → ShellWorker (one-shot)      — always allowed
    #   direct_exec  → write to persistent PTY     — always allowed
    #   distill_exec → DistillerWorker (pure)      — blocked while _executing

    def _on_input_submit(self) -> None:
        text = self._input_line.text().strip()
        if not text:
            return
        self._input_line.clear()

        if text.startswith("$"):
            self._cleanup_worker()
            self._worker = ShellWorker(text[1:].strip())
            self._worker.output_ready.connect(self._terminal.append_ansi_text)
            self._worker.task_started.connect(self._on_execution_started)
            self._worker.task_finished.connect(self._on_execution_finished)
            self._worker.start()
        elif self._mode == "direct_exec":
            ok = self._sys_terminal.write_command(text + "\r\n")
            if not ok:
                self._terminal.append_ansi_text("\033[31m[错误] CMD 进程异常，已尝试重启\033[0m\r\n")
        else:
            # distill_exec mode — block when a worker is already running
            if self._executing:
                print("[MainWindow] distill_exec 被阻塞 — _executing=True")
                self._input_line.setText(text)  # restore text so user can try again
                return
            self._cleanup_worker()
            self._distilled = False
            self._update_send_button()
            self._worker = DistillerWorker(
                text, DeepSeekProvider(),
                system_prompt=DISTILLER_PROMPT,
            )
            self._worker.finished.connect(self._on_distiller_finished)
            self._worker.error.connect(self._on_distiller_error)
            self._worker.start()

    # ── lifecycle ───────────────────────────────────────────────

    def closeEvent(self, event) -> None:  # noqa: N802
        self._sys_terminal.terminate()
        super().closeEvent(event)
