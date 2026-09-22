from __future__ import annotations

from io import BytesIO
import logging
from pathlib import Path

from PIL import Image, ImageOps
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QMouseEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QScroller,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from core.photo_selection import PhotoSelection
from photo.crop import fit_photo_to_slot


class PhotoChoiceCard(QFrame):
    clicked = Signal(int)

    def __init__(
        self, index: int, path: Path, slot_size: tuple[int, int] | None = None,
        mirror_photos: bool = False,
    ) -> None:
        super().__init__()
        self.index = index
        self.path = path
        self.mirror_photos = mirror_photos
        self._source_pixmap = self._load_thumbnail(slot_size)
        self.setObjectName("photoChoiceCard")
        self.setProperty("photoSelected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(210)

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

    def _load_thumbnail(self, slot_size: tuple[int, int] | None) -> QPixmap:
        if slot_size is None:
            return QPixmap(str(self.path))
        try:
            with Image.open(self.path) as source:
                source.draft("RGB", (slot_size[0] * 2, slot_size[1] * 2))
                prepared = ImageOps.exif_transpose(source).convert("RGB")
            try:
                fitted = fit_photo_to_slot(
                    prepared, slot_size, mirror=self.mirror_photos
                )
                try:
                    encoded = BytesIO()
                    fitted.save(encoded, "PNG")
                finally:
                    fitted.close()
            finally:
                prepared.close()
            pixmap = QPixmap()
            if pixmap.loadFromData(encoded.getvalue(), "PNG"):
                return pixmap
        except (OSError, ValueError):
            logging.getLogger("dsm_photo_booth").exception(
                "사진 선택 썸네일 crop 실패: %s", self.path
            )
        return QPixmap(str(self.path))

    def set_slot_size(self, slot_size: tuple[int, int] | None) -> None:
        self._source_pixmap = self._load_thumbnail(slot_size)
        self._refresh_thumbnail()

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


class PhotoPreviewLabel(QLabel):
    slot_clicked = Signal(int)

    def __init__(self, text: str = "") -> None:
        super().__init__(text)
        self._slot_regions: list[tuple[int, int, int, int, int]] = []
        self._canvas_size = (1, 1)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(420, 630)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(240, 360)

    def set_slot_regions(
        self,
        photo_slots: list[list[int]] | list[tuple[int, int, int, int]],
        copy_offsets: list[list[int]] | list[tuple[int, int]],
        canvas_size: tuple[int, int],
    ) -> None:
        regions: list[tuple[int, int, int, int, int]] = []
        for order, raw_slot in enumerate(photo_slots):
            x, y, width, height = (int(value) for value in raw_slot)
            for raw_offset in copy_offsets:
                offset_x, offset_y = (int(value) for value in raw_offset)
                regions.append(
                    (order, x + offset_x, y + offset_y, width, height)
                )
        self._slot_regions = regions
        self._canvas_size = canvas_size

    def slot_at(self, position) -> int | None:
        pixmap = self.pixmap()
        if pixmap is None or pixmap.isNull():
            return None
        content = self.contentsRect()
        left = content.x() + (content.width() - pixmap.width()) // 2
        top = content.y() + (content.height() - pixmap.height()) // 2
        relative_x = position.x() - left
        relative_y = position.y() - top
        if not (
            0 <= relative_x < pixmap.width()
            and 0 <= relative_y < pixmap.height()
        ):
            return None
        canvas_x = relative_x * self._canvas_size[0] / pixmap.width()
        canvas_y = relative_y * self._canvas_size[1] / pixmap.height()
        for order, x, y, width, height in self._slot_regions:
            if x <= canvas_x < x + width and y <= canvas_y < y + height:
                return order
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            order = self.slot_at(event.position().toPoint())
            if order is not None:
                self.slot_clicked.emit(order)
                event.accept()
                return
        super().mousePressEvent(event)


class PhotoCardScrollArea(QScrollArea):
    resized = Signal()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.resized.emit()


class PhotoSelectionPage(QWidget):
    selection_confirmed = Signal(object)
    selection_changed = Signal(object)

    def __init__(self, mirror_photos: bool = False) -> None:
        super().__init__()
        self.mirror_photos = mirror_photos
        self.model: PhotoSelection | None = None
        self.cards: list[PhotoChoiceCard] = []
        self._column_count = 0
        self._preview_pixmap = QPixmap()
        self._thumbnail_slot_size: tuple[int, int] | None = None
        self._layout_id = ""
        outer = QVBoxLayout(self)
        outer.setContentsMargins(48, 30, 48, 38)
        outer.setSpacing(20)

        title = QLabel("사진을 선택해 주세요")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        content = QHBoxLayout()
        content.setSpacing(30)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(18)
        self.grid.setVerticalSpacing(16)
        self.grid_scroll = PhotoCardScrollArea()
        self.grid_scroll.setObjectName("photoCardScroll")
        self.grid_scroll.setWidgetResizable(True)
        self.grid_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.grid_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.grid_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.grid_scroll.setWidget(self.grid_host)
        self.grid_scroll.resized.connect(self._reflow_cards)
        QScroller.grabGesture(
            self.grid_scroll.viewport(),
            QScroller.ScrollerGestureType.LeftMouseButtonGesture,
        )

        preview_panel = QVBoxLayout()
        preview_panel.setContentsMargins(0, 0, 0, 0)
        preview_panel.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_panel.addStretch(1)
        self.final_preview = PhotoPreviewLabel("사진을 순서대로 선택해 주세요")
        self.final_preview.setObjectName("finalFramePreview")
        self.final_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.final_preview.setMinimumSize(240, 360)
        self.final_preview.setMaximumSize(420, 630)
        self.final_preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.final_preview.slot_clicked.connect(self.deselect_preview_slot)
        preview_panel.addWidget(self.final_preview, 0, Qt.AlignmentFlag.AlignCenter)
        self.cut_guide_label = QLabel("가운데를 잘라 사용해 주세요.")
        self.cut_guide_label.setObjectName("cutGuide")
        self.cut_guide_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cut_guide_label.hide()
        preview_panel.setSpacing(12)
        preview_panel.addWidget(self.cut_guide_label)
        preview_panel.addStretch(1)

        self.action_panel = QFrame()
        self.action_panel.setObjectName("stepActionPanel")
        self.action_panel.setMinimumWidth(500)
        self.action_panel.setMaximumWidth(1160)
        self.action_panel.setMinimumHeight(620)
        self.action_panel.setMaximumHeight(810)
        self.action_panel.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )
        action_layout = QVBoxLayout(self.action_panel)
        action_layout.setContentsMargins(30, 28, 30, 28)
        action_layout.setSpacing(18)
        action_layout.addWidget(self.grid_scroll, 1)
        self.selection_status = QLabel("0 / 4")
        self.selection_status.setObjectName("selectionStatus")
        self.selection_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.confirm_button = QPushButton("선택 완료")
        self.confirm_button.setEnabled(False)
        self.confirm_button.clicked.connect(self._confirm)

        action_layout.addWidget(self.selection_status)
        action_layout.addWidget(self.confirm_button)
        self.panel_column = QVBoxLayout()
        self.panel_column.setContentsMargins(0, 0, 0, 0)
        self.panel_column.setSpacing(0)
        self.panel_column.addStretch(1)
        self.panel_column.addWidget(self.action_panel)
        self._panel_bottom_gap = QSpacerItem(
            0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed
        )
        self.panel_column.addItem(self._panel_bottom_gap)
        self._panel_bottom_stretch = QSpacerItem(
            0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding
        )
        self.panel_column.addItem(self._panel_bottom_stretch)
        content.addLayout(preview_panel, 35)
        content.addLayout(self.panel_column, 65)

        outer.addWidget(title)
        outer.addLayout(content, 1)

    def set_photos(self, paths: list[Path], required_count: int = 4) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.model = PhotoSelection(paths, required_count)
        self.grid_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
            if len(paths) == 4
            else Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.cards = []
        self._column_count = 0
        for index, path in enumerate(paths):
            card = PhotoChoiceCard(
                index, path, self._thumbnail_slot_size, self.mirror_photos
            )
            card.clicked.connect(self.select_index)
            self.cards.append(card)
        self._update_panel_layout()
        self._reflow_cards()
        self.set_busy(False)
        self._refresh_selection()

    def _reflow_cards(self) -> None:
        if not self.cards:
            return
        desired_columns = 4 if len(self.cards) >= 7 else 3 if len(self.cards) >= 5 else 2
        available_width = self.grid_scroll.viewport().width()
        spacing = self.grid.horizontalSpacing()
        min_card_width = 210
        columns = (
            desired_columns
            if available_width >= desired_columns * min_card_width + (desired_columns - 1) * spacing
            else 2
        )
        if columns == self._column_count:
            return
        while self.grid.count():
            self.grid.takeAt(0)
        for index, card in enumerate(self.cards):
            self.grid.addWidget(card, index // columns, index % columns)
        self._column_count = columns
        self.grid.invalidate()
        self.grid_host.adjustSize()

    def set_preview_layout(
        self,
        photo_slots: list[list[int]] | list[tuple[int, int, int, int]],
        copy_offsets: list[list[int]] | list[tuple[int, int]],
        canvas_size: tuple[int, int],
        layout_id: str = "",
    ) -> None:
        self._thumbnail_slot_size = (
            (int(photo_slots[0][2]), int(photo_slots[0][3]))
            if photo_slots else None
        )
        for card in self.cards:
            card.set_slot_size(self._thumbnail_slot_size)
        self.final_preview.set_slot_regions(
            photo_slots,
            copy_offsets,
            canvas_size,
        )
        self.cut_guide_label.setVisible(layout_id == "vertical_strip")
        self._layout_id = layout_id
        self._update_panel_layout()

    def _update_panel_layout(self) -> None:
        enlarge_grid = self._layout_id == "grid_2x2" and 4 <= len(self.cards) <= 8
        self.action_panel.setMinimumHeight(
            700 if 4 <= len(self.cards) <= 8 else 620
        )
        self._panel_bottom_gap.changeSize(
            0, 30 if enlarge_grid else 0,
            QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed,
        )
        self._panel_bottom_stretch.changeSize(
            0, 0, QSizePolicy.Policy.Minimum,
            QSizePolicy.Policy.Fixed if enlarge_grid else QSizePolicy.Policy.Expanding,
        )
        self.panel_column.setStretch(0, 0 if enlarge_grid else 1)
        self.panel_column.setStretch(1, 1 if enlarge_grid else 0)
        self.panel_column.setStretch(3, 0 if enlarge_grid else 1)
        self.panel_column.invalidate()

    def deselect_preview_slot(self, order: int) -> None:
        if self.model is None or not self.grid_host.isEnabled():
            return
        selected_indices = self.model.selected_indices
        if not 0 <= order < len(selected_indices):
            return
        self.model.toggle(selected_indices[order])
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
        self._column_count = 0
        self._thumbnail_slot_size = None
        self._layout_id = ""
        self._update_panel_layout()
        self.grid_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.cut_guide_label.hide()
        self._preview_pixmap = QPixmap()
        self.final_preview.setPixmap(QPixmap())
        self.final_preview.setText("사진을 순서대로 선택해 주세요")
        self.final_preview.set_slot_regions([], [], (1, 1))
        self.selection_status.setText("0 / 4")
        self.confirm_button.setEnabled(False)
        self.grid_host.setEnabled(True)

    def _refresh_selection(self) -> None:
        if self.model is None:
            return
        for index, card in enumerate(self.cards):
            card.set_selection_number(self.model.selection_number(index))
        selected_count = len(self.model.selected_indices)
        self.selection_status.setText(f"{selected_count} / {self.model.required_count}")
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
                self.final_preview.contentsRect().size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if not self._preview_pixmap.isNull():
            self.final_preview.setPixmap(
                self._preview_pixmap.scaled(
                    self.final_preview.contentsRect().size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def _confirm(self) -> None:
        if self.model is None or not self.model.is_complete:
            return
        self.set_busy(True)
        self.selection_confirmed.emit(self.model.selected_photos)
