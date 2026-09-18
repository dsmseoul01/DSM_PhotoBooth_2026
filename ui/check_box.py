from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QCheckBox


class KioskCheckBox(QCheckBox):
    """Touch-friendly checkbox with a visible check mark on dark screens."""

    def __init__(self, text: str, *, minimum_height: int = 48) -> None:
        super().__init__(text)
        self.setMinimumHeight(minimum_height)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box_size = 30
        box = QRectF(2, (self.height() - box_size) / 2, box_size, box_size)
        enabled = self.isEnabled()
        border = QColor("#c8c8c8" if enabled else "#676767")
        fill = QColor("#f4f4f4" if enabled else "#8a8a8a")
        painter.setPen(QPen(border, 2))
        painter.setBrush(fill if self.isChecked() else QColor("#242424"))
        painter.drawRoundedRect(box, 6, 6)
        if self.isChecked():
            painter.setPen(
                QPen(
                    QColor("#171717"),
                    3,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap,
                    Qt.PenJoinStyle.RoundJoin,
                )
            )
            center_y = self.height() // 2
            painter.drawLine(9, center_y, 15, center_y + 6)
            painter.drawLine(15, center_y + 6, 26, center_y - 7)
        painter.setPen(QColor("#e2e2e2" if enabled else "#777777"))
        painter.setFont(self.font())
        painter.drawText(
            QRectF(50, 0, max(0, self.width() - 50), self.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap,
            self.text(),
        )

