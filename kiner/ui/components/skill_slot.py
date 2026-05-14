from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QButtonGroup, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

_SKILLS: list[tuple[str, str, str]] = [
    ("GENERAL",   "【 通用分析 】", "#10B981"),
    ("CREATIVE",  "【 设想合成 】", "#F59E0B"),
    ("PLANNER",   "【 规划架构 】", "#3B82F6"),
    ("EXECUTIVE", "【 决策执行 】", "#A78BFA"),
]

_BUTTON_QSS = """
    QPushButton {{
        background-color: #1E293B;
        color: #94A3B8;
        border: 1px solid #334155;
        border-radius: 6px;
        padding: 10px 8px;
        font-family: "Microsoft YaHei", "SimHei", sans-serif;
        font-size: 13px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background-color: #273548;
        border: 1px solid {color};
        color: {color};
    }}
    QPushButton:checked {{
        background-color: #064E3B;
        border: 1px solid {color};
        color: {color};
    }}
"""


class SkillSlotPanel(QWidget):
    """Synapse Slots — Claude execution-mode selector.

    Emits ``mode_changed(key)`` whenever the user picks a skill.
    """

    mode_changed = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("synapsePanel")
        self._current = "GENERAL"

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        title = QLabel("Synapse Slots  ·  技能槽")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "QLabel { color: #71717A; font-family: 'Microsoft YaHei';"
            " font-size: 10px; padding: 2px 0; }"
        )
        root.addWidget(title)

        grid = QHBoxLayout()
        grid.setSpacing(4)
        root.addLayout(grid)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)

        for key, text, color in _SKILLS:
            btn = QPushButton(text)
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(_BUTTON_QSS.format(color=color))
            grid.addWidget(btn)
            self._group.addButton(btn)
            setattr(self, f"_btn_{key}", btn)

        self._group.buttonClicked.connect(self._on_click)
        # select default
        self._btn_GENERAL.setChecked(True)

    @property
    def current_skill(self) -> str:
        return self._current

    def _on_click(self, btn: QPushButton) -> None:
        for key, text, _ in _SKILLS:
            candidate = getattr(self, f"_btn_{key}", None)
            if candidate is btn:
                self._current = key
                self.mode_changed.emit(key)
                return
