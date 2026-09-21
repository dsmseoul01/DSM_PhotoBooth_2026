from __future__ import annotations

from typing import Any

from PySide6.QtCore import QEvent, QSize, Qt, Signal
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
        return QSize(420, 630)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(240, 360)


class FrameCardScrollArea(QScrollArea):
    resized = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.viewport().installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.viewport() and event.type() == QEvent.Type.Resize:
            self.resized.emit()
        return super().eventFilter(watched, event)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.resized.emit()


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
    large_preview_requested = Signal(str, str)

    def __init__(self) -> None:
        super().__init__()
        self.selected_frame_id = ""
        self.selected_filter_id = "normal"
        self.cards: dict[str, FrameDesignCard] = {}
        self._preview_cache: dict[str, QPixmap] = {}
        self._large_preview_cache: dict[tuple[str, str], QPixmap] = {}
        self._column_count = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 30, 48, 38)
        layout.setSpacing(20)
        title = QLabel("프레임 디자인을 선택해 주세요")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.large_preview = FramePreviewLabel("프레임 미리보기")
        self.large_preview.setObjectName("frameLargePreview")
        self.large_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.large_preview.setMinimumSize(240, 360)
        self.large_preview.setMaximumSize(420, 630)
        self.large_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        preview_column = QVBoxLayout()
        preview_column.setContentsMargins(0, 0, 0, 0)
        preview_column.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_column.addStretch(1)
        preview_column.addWidget(self.large_preview, 0, Qt.AlignmentFlag.AlignCenter)
        self.cut_guide_label = QLabel("가운데를 잘라 사용해 주세요.")
        self.cut_guide_label.setObjectName("cutGuide")
        self.cut_guide_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cut_guide_label.hide()
        preview_column.setSpacing(12)
        preview_column.addWidget(self.cut_guide_label)
        preview_column.addStretch(1)

        self.card_host = QWidget()
        self.card_layout = QGridLayout(self.card_host)
        self.card_layout.setContentsMargins(0, 0, 0, 0)
        self.card_layout.setHorizontalSpacing(12)
        self.card_layout.setVerticalSpacing(12)
        self.card_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.card_scroll = FrameCardScrollArea()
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
        self.card_scroll.resized.connect(self._reflow_cards)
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

        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(10)
        filter_label = QLabel("필터")
        filter_label.setObjectName("filterLabel")
        filter_layout.addWidget(filter_label)
        self.filter_buttons: dict[str, QPushButton] = {}
        for filter_id, label in (
            ("normal", "기본"),
            ("bright", "화사하게"),
            ("grayscale", "흑백"),
        ):
            button = QPushButton(label)
            button.setObjectName("filterButton")
            button.clicked.connect(
                lambda _checked=False, selected=filter_id: self.select_filter(selected)
            )
            self.filter_buttons[filter_id] = button
            filter_layout.addWidget(button)
        filter_layout.addStretch(1)

        action_panel = QFrame()
        action_panel.setObjectName("stepActionPanel")
        action_panel.setMinimumWidth(500)
        action_panel.setMaximumWidth(1160)
        action_panel.setMinimumHeight(620)
        action_panel.setMaximumHeight(920)
        action_panel.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )
        action_layout = QVBoxLayout(action_panel)
        action_layout.setContentsMargins(30, 28, 30, 28)
        action_layout.setSpacing(18)
        action_layout.addWidget(self.card_scroll, 1)
        action_layout.addLayout(filter_layout)
        action_layout.addLayout(buttons)
        self._refresh_filter_buttons()

        body = QHBoxLayout()
        body.setSpacing(30)
        body.addLayout(preview_column, 35)
        body.addWidget(action_panel, 65)
        layout.addWidget(title)
        layout.addLayout(body, 1)

    def set_frames(
        self,
        layout_name: str,
        frames: list[dict[str, Any]],
        previews: dict[str, QPixmap],
        default_frame_id: str,
        large_previews: dict[str, QPixmap] | None = None,
        layout_id: str = "",
    ) -> None:
        while self.card_layout.count():
            item = self.card_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.cards = {}
        self._column_count = 0
        self.selected_frame_id = ""
        self.selected_filter_id = "normal"
        self._refresh_filter_buttons()
        self.capture_button.setEnabled(False)
        self._preview_cache = dict(previews)
        self._large_preview_cache = {
            (frame_id, "normal"): preview
            for frame_id, preview in (large_previews or {}).items()
        }
        self.cut_guide_label.setVisible(layout_id == "vertical_strip")
        for frame in frames:
            frame_id = str(frame["id"])
            card = FrameDesignCard(
                frame_id,
                frame_id,
                previews.get(frame_id, QPixmap()),
            )
            card.clicked.connect(self.select_frame)
            self.cards[frame_id] = card
        self._reflow_cards()
        self.select_frame(default_frame_id)

    def reset(self) -> None:
        while self.card_layout.count():
            item = self.card_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.cards = {}
        self._column_count = 0
        self._preview_cache = {}
        self._large_preview_cache = {}
        self.cut_guide_label.hide()
        self.selected_frame_id = ""
        self.selected_filter_id = "normal"
        self._refresh_filter_buttons()
        self.large_preview.clear()
        self.capture_button.setEnabled(False)

    def select_frame(self, frame_id: str) -> None:
        if frame_id not in self.cards:
            return
        self.selected_frame_id = frame_id
        for card_id, card in self.cards.items():
            card.set_selected(card_id == frame_id)
        self._refresh_large_preview()
        self.capture_button.setEnabled(
            (frame_id, self.selected_filter_id) in self._large_preview_cache
        )
        self._request_large_preview()

    def select_filter(self, filter_id: str) -> None:
        if filter_id not in self.filter_buttons:
            return
        self.selected_filter_id = filter_id
        self._refresh_filter_buttons()
        self._refresh_large_preview()
        self.capture_button.setEnabled(
            (self.selected_frame_id, filter_id) in self._large_preview_cache
        )
        self._request_large_preview()

    def set_filtered_large_preview(
        self, frame_id: str, filter_id: str, preview: QPixmap
    ) -> None:
        if preview.isNull():
            return
        self._large_preview_cache[(frame_id, filter_id)] = preview
        if (
            frame_id == self.selected_frame_id
            and filter_id == self.selected_filter_id
        ):
            self._refresh_large_preview()
            self.capture_button.setEnabled(True)

    def set_large_preview_failed(self, frame_id: str, filter_id: str) -> None:
        if frame_id == self.selected_frame_id and filter_id == self.selected_filter_id:
            self.large_preview.setPixmap(QPixmap())
            self.large_preview.setText("미리보기를 표시할 수 없습니다")
            self.capture_button.setEnabled(True)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh_large_preview()

    def _reflow_cards(self) -> None:
        if not self.cards:
            return
        card = next(iter(self.cards.values()))
        spacing = self.card_layout.horizontalSpacing()
        viewport_width = self.card_scroll.viewport().width()
        available_width = max(0, viewport_width - 24)
        columns = max(
            1,
            min(
                5,
                len(self.cards),
                (available_width + spacing) // (card.width() + spacing),
            ),
        )
        grid_width = columns * card.width() + (columns - 1) * spacing
        left_margin = max(0, (viewport_width - grid_width) // 2)
        right_margin = max(0, viewport_width - grid_width - left_margin)
        if columns != self._column_count:
            while self.card_layout.count():
                self.card_layout.takeAt(0)
            for index, current_card in enumerate(self.cards.values()):
                self.card_layout.addWidget(current_card, index // columns, index % columns)
            self._column_count = columns
        margins = self.card_layout.contentsMargins()
        if margins.left() != left_margin or margins.right() != right_margin:
            self.card_layout.setContentsMargins(left_margin, 0, right_margin, 0)
        self.card_layout.invalidate()
        self.card_host.updateGeometry()

    def _refresh_large_preview(self) -> None:
        preview = self._large_preview_cache.get(
            (self.selected_frame_id, self.selected_filter_id), QPixmap()
        )
        if preview.isNull():
            current = self.large_preview.pixmap()
            if current is None or current.isNull():
                self.large_preview.setText("미리보기 준비 중…")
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

    def _refresh_filter_buttons(self) -> None:
        for filter_id, button in self.filter_buttons.items():
            button.setProperty("filterSelected", filter_id == self.selected_filter_id)
            button.style().unpolish(button)
            button.style().polish(button)

    def _request_large_preview(self) -> None:
        cache_key = (self.selected_frame_id, self.selected_filter_id)
        if self.selected_frame_id and cache_key not in self._large_preview_cache:
            self.large_preview_requested.emit(
                self.selected_frame_id, self.selected_filter_id
            )
