from __future__ import annotations

from typing import Any

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QScroller,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class FramePreviewLabel(QLabel):
    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(500, 750)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(280, 420)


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
        self.setFixedSize(150, 218)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        self.source_preview = preview
        self.thumbnail = QLabel("미리보기 없음")
        self.thumbnail.setObjectName("frameDesignThumbnail")
        self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail.setFixedSize(128, 192)
        self.thumbnail.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        self._refresh_thumbnail()
        self.thumbnail.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(self.thumbnail, 0, Qt.AlignmentFlag.AlignCenter)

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
        self._preview_cache: dict[str, QPixmap] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(64, 30, 64, 38)
        layout.setSpacing(20)
        title = QLabel("프레임 디자인을 선택해 주세요")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.large_preview = FramePreviewLabel("프레임 미리보기")
        self.large_preview.setObjectName("frameLargePreview")
        self.large_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.large_preview.setMinimumSize(280, 420)
        self.large_preview.setMaximumSize(500, 750)
        self.large_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        preview_column = QVBoxLayout()
        preview_column.setContentsMargins(0, 0, 0, 0)
        preview_column.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_column.addStretch(1)
        preview_column.addWidget(self.large_preview, 0, Qt.AlignmentFlag.AlignCenter)
        preview_column.addStretch(1)

        self.card_host = QWidget()
        self.card_layout = QGridLayout(self.card_host)
        self.card_layout.setContentsMargins(0, 0, 0, 0)
        self.card_layout.setHorizontalSpacing(12)
        self.card_layout.setVerticalSpacing(12)
        self.card_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        self.card_scroll = QScrollArea()
        self.card_scroll.setObjectName("frameCardScroll")
        self.card_scroll.setWidgetResizable(True)
        self.card_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.card_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.card_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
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

        action_panel = QFrame()
        action_panel.setObjectName("stepActionPanel")
        action_panel.setMinimumWidth(360)
        action_panel.setMaximumWidth(620)
        action_panel.setMinimumHeight(620)
        action_panel.setMaximumHeight(810)
        action_panel.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )
        action_layout = QVBoxLayout(action_panel)
        action_layout.setContentsMargins(30, 28, 30, 28)
        action_layout.setSpacing(18)
        action_layout.addWidget(self.card_scroll, 1)
        action_layout.addLayout(buttons)

        body = QHBoxLayout()
        body.setSpacing(46)
        body.addLayout(preview_column, 6)
        body.addWidget(action_panel, 4, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(title)
        layout.addLayout(body, 1)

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
        self.selected_frame_id = ""
        self.capture_button.setEnabled(False)
        self._preview_cache = dict(previews)
        for index, frame in enumerate(frames):
            frame_id = str(frame["id"])
            card = FrameDesignCard(
                frame_id,
                str(frame.get("display_name", frame_id)),
                previews.get(frame_id, QPixmap()),
            )
            card.clicked.connect(self.select_frame)
            self.card_layout.addWidget(card, index // 3, index % 3)
            self.cards[frame_id] = card
        self.select_frame(default_frame_id)

    def reset(self) -> None:
        while self.card_layout.count():
            item = self.card_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.cards = {}
        self._preview_cache = {}
        self.selected_frame_id = ""
        self.large_preview.clear()
        self.capture_button.setEnabled(False)

    def select_frame(self, frame_id: str) -> None:
        if frame_id not in self.cards:
            return
        self.selected_frame_id = frame_id
        for card_id, card in self.cards.items():
            card.set_selected(card_id == frame_id)
        self._refresh_large_preview()
        self.capture_button.setEnabled(True)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh_large_preview()

    def _refresh_large_preview(self) -> None:
        preview = self._preview_cache.get(self.selected_frame_id, QPixmap())
        if preview.isNull():
            self.large_preview.setPixmap(QPixmap())
            self.large_preview.setText("미리보기를 표시할 수 없습니다")
            return
        self.large_preview.setText("")
        self.large_preview.setPixmap(
            preview.scaled(
                self.large_preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _request_capture(self) -> None:
        if self.selected_frame_id:
            self.capture_requested.emit(self.selected_frame_id)
