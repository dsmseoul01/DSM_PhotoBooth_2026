from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, Signal
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class LayoutThumbnail(QWidget):
    def __init__(self, layout_id: str) -> None:
        super().__init__()
        self.layout_id = layout_id
        self.setMinimumSize(150, 210)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        sheet = QRectF(24, 8, self.width() - 48, self.height() - 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#eeeeef"))
        painter.drawRoundedRect(sheet, 7, 7)

        inner = sheet.adjusted(10, 12, -10, -26)
        painter.setBrush(QColor("#a8a8ad"))
        if self.layout_id == "grid_2x2":
            gap = 6
            cell_width = (inner.width() - gap) / 2
            cell_height = (inner.height() - gap) / 2
            for row in range(2):
                for column in range(2):
                    painter.drawRoundedRect(
                        QRectF(
                            inner.left() + column * (cell_width + gap),
                            inner.top() + row * (cell_height + gap),
                            cell_width,
                            cell_height,
                        ),
                        3,
                        3,
                    )
        else:
            gap = 5
            cell_height = (inner.height() - gap * 3) / 4
            for row in range(4):
                painter.drawRoundedRect(
                    QRectF(
                        inner.left(),
                        inner.top() + row * (cell_height + gap),
                        inner.width(),
                        cell_height,
                    ),
                    3,
                    3,
                )

        painter.setPen(QPen(QColor("#55555b"), 2))
        painter.drawLine(
            int(sheet.left() + 12),
            int(sheet.bottom() - 13),
            int(sheet.right() - 12),
            int(sheet.bottom() - 13),
        )


class LayoutCard(QFrame):
    clicked = Signal(str)

    def __init__(self, layout_id: str, title: str, description: str) -> None:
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
        thumbnail = LayoutThumbnail(layout_id)
        title_label = QLabel(title)
        title_label.setObjectName("cardTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        description_label = QLabel(description)
        description_label.setObjectName("cardDescription")
        description_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        description_label.setWordWrap(True)
        for child in (title_label, description_label):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout.addWidget(thumbnail, 1)
        layout.addWidget(title_label)
        layout.addWidget(description_label)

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
        self.selected_layout_id = "grid_2x2"
        layout = QVBoxLayout(self)
        layout.setContentsMargins(70, 38, 70, 42)
        layout.setSpacing(22)

        title = QLabel("프레임을 선택해 주세요")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle = QLabel("사진 배치를 선택한 뒤 실제 프레임 디자인을 고릅니다")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        cards = QHBoxLayout()
        cards.setSpacing(30)
        self.cards = {
            "grid_2x2": LayoutCard(
                "grid_2x2", "2×2 4컷", "같은 크기의 사진을 2행 2열로 배치"
            ),
            "vertical_strip": LayoutCard(
                "vertical_strip", "세로 4컷", "사진 네 장을 위에서 아래로 배치"
            ),
        }
        for card in self.cards.values():
            card.clicked.connect(self.select_layout)
            cards.addWidget(card)

        buttons = QHBoxLayout()
        back_button = QPushButton("뒤로")
        back_button.setObjectName("secondary")
        back_button.clicked.connect(self.back_requested)
        self.capture_button = QPushButton("다음: 디자인 선택")
        self.capture_button.clicked.connect(self._request_capture)
        buttons.addWidget(back_button, 1)
        buttons.addWidget(self.capture_button, 2)

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addLayout(cards, 1)
        layout.addLayout(buttons)
        self.select_layout(self.selected_layout_id)

    def reset_selection(self, layout_id: str = "grid_2x2") -> None:
        self.select_layout(layout_id)

    def select_layout(self, layout_id: str) -> None:
        if layout_id not in self.cards:
            return
        self.selected_layout_id = layout_id
        for card_id, card in self.cards.items():
            card.set_selected(card_id == layout_id)

    def _request_capture(self) -> None:
        self.capture_requested.emit(self.selected_layout_id)
