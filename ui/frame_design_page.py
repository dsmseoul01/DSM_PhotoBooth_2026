from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QScroller,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class FrameDesignCard(QFrame):
    clicked = Signal(str)

    def __init__(self, frame_id: str, title: str, preview: QPixmap) -> None:
        super().__init__()
        self.frame_id = frame_id
        self.setObjectName("frameDesignCard")
        self.setProperty("cardSelected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(title)
        self.setFixedWidth(250)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 12)
        layout.setSpacing(8)
        self.source_preview = preview
        self.thumbnail = QLabel("미리보기 없음")
        self.thumbnail.setObjectName("frameDesignThumbnail")
        self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail.setMinimumSize(210, 315)
        self.thumbnail.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._refresh_thumbnail()
        self.title_label = QLabel(title)
        self.title_label.setObjectName("cardTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.check = QLabel("✓ 선택됨")
        self.check.setObjectName("designCheck")
        self.check.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.check.hide()
        for child in (self.thumbnail, self.title_label, self.check):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.thumbnail, 1)
        layout.addWidget(self.title_label)
        layout.addWidget(self.check)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh_thumbnail()

    def _refresh_thumbnail(self) -> None:
        if self.source_preview.isNull() or self.thumbnail.size().isEmpty():
            return
        self.thumbnail.setPixmap(
            self.source_preview.scaled(
                self.thumbnail.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def set_selected(self, selected: bool) -> None:
        self.setProperty("cardSelected", selected)
        self.check.setVisible(selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.frame_id)
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() in {Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space}:
            self.clicked.emit(self.frame_id)
            event.accept()
            return
        super().keyPressEvent(event)


class FrameDesignPage(QWidget):
    back_requested = Signal()
    capture_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.selected_frame_id = ""
        self.cards: dict[str, FrameDesignCard] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(42, 28, 42, 34)
        layout.setSpacing(18)
        title = QLabel("프레임 디자인을 선택해 주세요")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle = QLabel()
        self.subtitle.setObjectName("subtitle")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.card_host = QWidget()
        self.card_layout = QHBoxLayout(self.card_host)
        self.card_layout.setContentsMargins(0, 0, 0, 0)
        self.card_layout.setSpacing(16)
        self.card_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.card_scroll = QScrollArea()
        self.card_scroll.setObjectName("frameCardScroll")
        self.card_scroll.setWidgetResizable(True)
        self.card_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.card_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.card_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.card_scroll.setWidget(self.card_host)
        QScroller.grabGesture(
            self.card_scroll.viewport(),
            QScroller.ScrollerGestureType.LeftMouseButtonGesture,
        )

        buttons = QHBoxLayout()
        back_button = QPushButton("뒤로")
        back_button.setObjectName("secondary")
        back_button.clicked.connect(self.back_requested)
        self.capture_button = QPushButton("이 디자인으로 완성")
        self.capture_button.clicked.connect(self._request_capture)
        buttons.addWidget(back_button, 1)
        buttons.addWidget(self.capture_button, 2)

        layout.addWidget(title)
        layout.addWidget(self.subtitle)
        layout.addWidget(self.card_scroll, 1)
        layout.addLayout(buttons)

    def set_frames(
        self,
        layout_name: str,
        frames: list[dict[str, Any]],
        previews: dict[str, QPixmap],
        default_frame_id: str,
    ) -> None:
        while self.card_layout.count():
            item = self.card_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.cards = {}
        self.subtitle.setText(f"{layout_name} · 방금 고른 사진으로 비교해 보세요")
        for frame in frames:
            frame_id = str(frame["id"])
            card = FrameDesignCard(
                frame_id,
                str(frame.get("display_name", frame_id)),
                previews.get(frame_id, QPixmap()),
            )
            card.clicked.connect(self.select_frame)
            self.card_layout.addWidget(card)
            self.cards[frame_id] = card
        self.card_host.setMinimumWidth(max(1, len(frames)) * 250 + max(0, len(frames) - 1) * 16)
        self.select_frame(default_frame_id)

    def reset(self) -> None:
        while self.card_layout.count():
            item = self.card_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.cards = {}
        self.selected_frame_id = ""
        self.subtitle.clear()
        self.capture_button.setEnabled(False)

    def select_frame(self, frame_id: str) -> None:
        if frame_id not in self.cards:
            return
        self.selected_frame_id = frame_id
        for card_id, card in self.cards.items():
            card.set_selected(card_id == frame_id)
        self.capture_button.setEnabled(True)

    def _request_capture(self) -> None:
        if self.selected_frame_id:
            self.capture_requested.emit(self.selected_frame_id)
