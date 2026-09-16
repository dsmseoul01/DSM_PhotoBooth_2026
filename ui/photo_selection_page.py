from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.photo_selection import PhotoSelection


class PhotoChoiceCard(QFrame):
    clicked = Signal(int)

    def __init__(self, index: int, path: Path) -> None:
        super().__init__()
        self.index = index
        self._source_pixmap = QPixmap(str(path))
        self.setObjectName("photoChoiceCard")
        self.setProperty("photoSelected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(5)
        self.thumbnail = QLabel()
        self.thumbnail.setObjectName("photoThumbnail")
        self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail.setMinimumSize(190, 112)
        self.thumbnail.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.thumbnail.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._refresh_thumbnail()
        self.selection_overlay = QFrame(self.thumbnail)
        self.selection_overlay.setObjectName("photoSelectionOverlay")
        self.selection_overlay.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )
        self.selection_overlay.hide()
        self.badge = QLabel(self.thumbnail)
        self.badge.setObjectName("selectionBadge")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setFixedSize(42, 42)
        self.badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.badge.hide()
        layout.addWidget(self.thumbnail, 1)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._refresh_thumbnail()
        self._position_selection_indicator()

    def _refresh_thumbnail(self) -> None:
        if self._source_pixmap.isNull() or self.thumbnail.size().isEmpty():
            return
        self.thumbnail.setPixmap(
            self._source_pixmap.scaled(
                self.thumbnail.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def _position_selection_indicator(self) -> None:
        self.selection_overlay.setGeometry(self.thumbnail.rect())
        margin = 10
        self.badge.move(
            max(margin, self.thumbnail.width() - self.badge.width() - margin),
            margin,
        )
        self.selection_overlay.raise_()
        self.badge.raise_()

    def set_selection_number(self, number: int | None) -> None:
        selected = number is not None
        self.setProperty("photoSelected", selected)
        self.badge.setText(str(number) if number is not None else "")
        self.selection_overlay.setVisible(selected)
        self.badge.setVisible(selected)
        self._position_selection_indicator()
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.index)
            event.accept()
            return
        super().mousePressEvent(event)


class PhotoSelectionPage(QWidget):
    selection_confirmed = Signal(object)
    selection_changed = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        self.model: PhotoSelection | None = None
        self.cards: list[PhotoChoiceCard] = []
        self._preview_pixmap = QPixmap()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 24)
        outer.setSpacing(10)

        title = QLabel("사진 4장을 선택해 주세요")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.guide = QLabel("선택한 순서대로 1 → 2 → 3 → 4 위치에 배치됩니다")
        self.guide.setObjectName("subtitle")
        self.guide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content = QHBoxLayout()
        content.setSpacing(24)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(16)
        preview_panel = QVBoxLayout()
        preview_title = QLabel("사진 배치 미리보기")
        preview_title.setObjectName("previewTitle")
        preview_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.final_preview = QLabel("사진을 순서대로 선택해 주세요")
        self.final_preview.setObjectName("finalFramePreview")
        self.final_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.final_preview.setMinimumSize(320, 480)
        preview_panel.addWidget(preview_title)
        preview_panel.addWidget(self.final_preview, 1)
        content.addWidget(self.grid_host, 5)
        content.addLayout(preview_panel, 4)
        self.selection_status = QLabel("0 / 4 선택")
        self.selection_status.setObjectName("selectionStatus")
        self.selection_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.confirm_button = QPushButton("선택 완료")
        self.confirm_button.setEnabled(False)
        self.confirm_button.clicked.connect(self._confirm)

        outer.addWidget(title)
        outer.addWidget(self.guide)
        outer.addLayout(content, 1)
        outer.addWidget(self.selection_status)
        outer.addWidget(self.confirm_button)

    def set_photos(self, paths: list[Path], required_count: int = 4) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.model = PhotoSelection(paths, required_count)
        self.cards = []
        for index, path in enumerate(paths):
            card = PhotoChoiceCard(index, path)
            card.clicked.connect(self.select_index)
            self.grid.addWidget(card, index // 2, index % 2)
            self.cards.append(card)
        self.set_busy(False)
        self._refresh_selection()

    def select_index(self, index: int) -> None:
        if self.model is None or not self.grid_host.isEnabled():
            return
        self.model.toggle(index)
        self._refresh_selection()

    def set_busy(self, busy: bool, message: str = "선택한 사진을 준비하고 있습니다…") -> None:
        self.grid_host.setEnabled(not busy)
        if busy:
            self.confirm_button.setEnabled(False)
            self.selection_status.setText(message)
        else:
            self._refresh_selection()

    def reset(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.model = None
        self.cards = []
        self._preview_pixmap = QPixmap()
        self.final_preview.setPixmap(QPixmap())
        self.final_preview.setText("사진을 순서대로 선택해 주세요")
        self.selection_status.setText("0 / 4 선택")
        self.confirm_button.setEnabled(False)
        self.grid_host.setEnabled(True)

    def _refresh_selection(self) -> None:
        if self.model is None:
            return
        for index, card in enumerate(self.cards):
            card.set_selection_number(self.model.selection_number(index))
        selected_count = len(self.model.selected_indices)
        self.selection_status.setText(
            f"{selected_count} / {self.model.required_count} 선택"
        )
        self.confirm_button.setEnabled(self.model.is_complete)
        self.selection_changed.emit(self.model.selected_photos)

    def set_preview(self, pixmap: QPixmap) -> None:
        self._preview_pixmap = pixmap
        if pixmap.isNull():
            self.final_preview.setPixmap(QPixmap())
            self.final_preview.setText("미리보기를 표시할 수 없습니다")
            return
        self.final_preview.setText("")
        self.final_preview.setPixmap(
            pixmap.scaled(
                self.final_preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if not self._preview_pixmap.isNull():
            self.final_preview.setPixmap(
                self._preview_pixmap.scaled(
                    self.final_preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def _confirm(self) -> None:
        if self.model is None or not self.model.is_complete:
            return
        self.set_busy(True)
        self.selection_confirmed.emit(self.model.selected_photos)
