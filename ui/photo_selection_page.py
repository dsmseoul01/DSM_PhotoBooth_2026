from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.photo_selection import PhotoSelection


class PhotoChoiceCard(QFrame):
    clicked = Signal(int)

    def __init__(self, index: int, path: Path) -> None:
        super().__init__()
        self.index = index
        self.setObjectName("photoChoiceCard")
        self.setProperty("photoSelected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(5)
        self.thumbnail = QLabel()
        self.thumbnail.setObjectName("photoThumbnail")
        self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail.setMinimumHeight(105)
        self.thumbnail.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        pixmap = QPixmap(str(path))
        if not pixmap.isNull():
            self.thumbnail.setPixmap(
                pixmap.scaled(
                    220,
                    140,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        self.badge = QLabel()
        self.badge.setObjectName("selectionBadge")
        self.badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.badge.hide()
        layout.addWidget(self.thumbnail, 1)
        layout.addWidget(self.badge)

    def set_selection_number(self, number: int | None) -> None:
        selected = number is not None
        self.setProperty("photoSelected", selected)
        self.badge.setText(f"✓  {number}" if number is not None else "")
        self.badge.setVisible(selected)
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

    def __init__(self) -> None:
        super().__init__()
        self.model: PhotoSelection | None = None
        self.cards: list[PhotoChoiceCard] = []
        outer = QVBoxLayout(self)
        outer.setContentsMargins(38, 28, 38, 32)
        outer.setSpacing(15)

        title = QLabel("사진 4장을 선택해 주세요")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.guide = QLabel("선택한 순서대로 1 → 2 → 3 → 4 위치에 배치됩니다")
        self.guide.setObjectName("subtitle")
        self.guide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(12)
        self.selection_status = QLabel("0 / 4 선택")
        self.selection_status.setObjectName("selectionStatus")
        self.selection_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.confirm_button = QPushButton("선택 완료")
        self.confirm_button.setEnabled(False)
        self.confirm_button.clicked.connect(self._confirm)

        outer.addWidget(title)
        outer.addWidget(self.guide)
        outer.addWidget(self.grid_host, 1)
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
            self.grid.addWidget(card, index // 4, index % 4)
            self.cards.append(card)
        self.set_busy(False)
        self._refresh_selection()

    def select_index(self, index: int) -> None:
        if self.model is None or not self.grid_host.isEnabled():
            return
        self.model.toggle(index)
        self._refresh_selection()

    def set_busy(self, busy: bool) -> None:
        self.grid_host.setEnabled(not busy)
        if busy:
            self.confirm_button.setEnabled(False)
            self.selection_status.setText("선택한 사진을 합성하고 있습니다…")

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

    def _confirm(self) -> None:
        if self.model is None or not self.model.is_complete:
            return
        self.set_busy(True)
        self.selection_confirmed.emit(self.model.selected_photos)
