from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.paths import app_root


LAYOUT_PREVIEW_DIRECTORY = (
    app_root() / "assets" / "layout_previews"
)
LAYOUT_PREVIEW_FILES = {
    "grid_2x2": LAYOUT_PREVIEW_DIRECTORY / "grid_2x2.png",
    "vertical_strip": LAYOUT_PREVIEW_DIRECTORY / "vertical_strip.png",
}


class LayoutThumbnail(QWidget):
    def __init__(self, layout_id: str) -> None:
        super().__init__()
        self.layout_id = layout_id
        self.preview_path = LAYOUT_PREVIEW_FILES[layout_id]
        self.pixmap = QPixmap(str(self.preview_path))
        self.setMinimumSize(150, 210)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event) -> None:  # noqa: N802
        if self.pixmap.isNull():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        scaled = self.pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        x = (self.width() - scaled.width()) // 2
        y = (self.height() - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)


class LayoutCard(QFrame):
    clicked = Signal(str)

    def __init__(self, layout_id: str, title: str, description: str = "") -> None:
        super().__init__()
        self.layout_id = layout_id
        self.setObjectName("layoutCard")
        self.setProperty("cardSelected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(title)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(10)
        self.thumbnail = LayoutThumbnail(layout_id)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("cardTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.description_label = QLabel(description)
        self.description_label.setObjectName("layoutCardDescription")
        self.description_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.description_label.setFixedHeight(22)
        for child in (self.title_label, self.description_label):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.thumbnail, 1)
        layout.addWidget(self.title_label)
        layout.addWidget(self.description_label)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("cardSelected", selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.layout_id)
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space}:
            self.clicked.emit(self.layout_id)
            event.accept()
            return
        super().keyPressEvent(event)


class FrameSelectionPage(QWidget):
    back_requested = Signal()
    capture_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.selected_layout_id: str | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(70, 38, 70, 42)
        layout.setSpacing(22)

        title = QLabel("사진 구성을 선택해 주세요")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        cards = QHBoxLayout()
        cards.setSpacing(30)
        self.cards = {
            "grid_2x2": LayoutCard("grid_2x2", "4-CUT"),
            "vertical_strip": LayoutCard(
                "vertical_strip",
                "4-CUT",
                "한 장(4x6 인화지)에 2쌍으로 인쇄 • 반으로 잘라 사용",
            ),
        }
        for card in self.cards.values():
            card.clicked.connect(self.select_layout)
            cards.addWidget(card)

        buttons = QHBoxLayout()
        self.back_button = QPushButton("뒤로")
        self.back_button.setObjectName("secondary")
        self.back_button.clicked.connect(self.back_requested)
        self.capture_button = QPushButton("촬영 시작")
        self.capture_button.clicked.connect(self._request_capture)
        buttons.addWidget(self.back_button, 1)
        buttons.addWidget(self.capture_button, 2)

        layout.addWidget(title)
        layout.addLayout(cards, 1)
        layout.addLayout(buttons)
        self.reset_selection()

    def reset_selection(self, layout_id: str | None = None) -> None:
        self.set_preparing(False)
        self.selected_layout_id = None
        for card in self.cards.values():
            card.set_selected(False)
        self.capture_button.setEnabled(False)
        if layout_id is not None:
            self.select_layout(layout_id)

    def select_layout(self, layout_id: str) -> None:
        if layout_id not in self.cards:
            return
        self.selected_layout_id = layout_id
        for card_id, card in self.cards.items():
            card.set_selected(card_id == layout_id)
        self.capture_button.setEnabled(True)

    def set_preparing(self, preparing: bool) -> None:
        self.back_button.setEnabled(not preparing)
        for card in self.cards.values():
            card.setEnabled(not preparing)
        self.capture_button.setText("카메라 준비 중..." if preparing else "촬영 시작")
        self.capture_button.setEnabled(
            not preparing and self.selected_layout_id is not None
        )

    def _request_capture(self) -> None:
        if self.selected_layout_id is not None:
            self.capture_requested.emit(self.selected_layout_id)
