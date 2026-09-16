from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.contact_repository import normalize_phone


class ConsentCheckBox(QCheckBox):
    """High-contrast consent control for the dark kiosk theme."""

    def __init__(self, text: str) -> None:
        super().__init__(text)
        self.setObjectName("contactConsent")
        self.setMinimumHeight(54)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        box_size = 30
        box = QRectF(2, (self.height() - box_size) / 2, box_size, box_size)
        painter.setPen(QPen(QColor("#c8c8c8"), 2))
        painter.setBrush(QColor("#f4f4f4") if self.isChecked() else QColor("#242424"))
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
            painter.drawLine(9, self.height() // 2, 15, self.height() // 2 + 6)
            painter.drawLine(15, self.height() // 2 + 6, 26, self.height() // 2 - 7)
        painter.setPen(QColor("#e2e2e2"))
        painter.setFont(self.font())
        painter.drawText(
            QRectF(50, 0, max(0, self.width() - 50), self.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap,
            self.text(),
        )


class ContactRow(QWidget):
    remove_requested = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.input = QLineEdit()
        self.input.setObjectName("contactInput")
        self.input.setPlaceholderText("010-1234-5678")
        self.input.setInputMethodHints(Qt.InputMethodHint.ImhDialableCharactersOnly)
        self.delete_button = QPushButton("삭제")
        self.delete_button.setObjectName("contactDeleteButton")
        self.delete_button.clicked.connect(lambda: self.remove_requested.emit(self))
        layout.addWidget(self.input, 1)
        layout.addWidget(self.delete_button)


class ContactDialog(QDialog):
    MAX_CONTACTS = 6

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.phone_numbers: list[str] = []
        self.rows: list[ContactRow] = []
        self.setWindowTitle("연락처로 받기")
        self.setModal(True)
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 30, 34, 30)
        layout.setSpacing(16)
        title = QLabel("사진을 받을 연락처를 입력해 주세요")
        title.setObjectName("contactTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rows_host = QVBoxLayout()
        self.rows_host.setSpacing(10)
        self.add_button = QPushButton("+ 연락처 추가")
        self.add_button.setObjectName("secondary")
        self.add_button.clicked.connect(self.add_contact_row)
        self.consent = ConsentCheckBox(
            "사진 전달을 위한 개인정보 수집 및 이용에 동의합니다."
        )
        self.error_label = QLabel()
        self.error_label.setObjectName("error")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.hide()

        buttons = QHBoxLayout()
        cancel = QPushButton("취소")
        cancel.setObjectName("secondary")
        cancel.clicked.connect(self.reject)
        register = QPushButton("등록")
        register.clicked.connect(self._register)
        buttons.addWidget(cancel)
        buttons.addWidget(register)

        layout.addWidget(title)
        layout.addLayout(self.rows_host)
        layout.addWidget(self.add_button)
        layout.addWidget(self.consent)
        layout.addWidget(self.error_label)
        layout.addLayout(buttons)
        self.add_contact_row()

    def add_contact_row(self) -> None:
        if len(self.rows) >= self.MAX_CONTACTS:
            return
        row = ContactRow()
        row.remove_requested.connect(self.remove_contact_row)
        self.rows.append(row)
        self.rows_host.addWidget(row)
        self._refresh_controls()
        row.input.setFocus()

    def remove_contact_row(self, row: ContactRow) -> None:
        if len(self.rows) <= 1 or row not in self.rows:
            return
        self.rows.remove(row)
        self.rows_host.removeWidget(row)
        row.deleteLater()
        self._refresh_controls()

    def _refresh_controls(self) -> None:
        self.add_button.setEnabled(len(self.rows) < self.MAX_CONTACTS)
        for row in self.rows:
            row.delete_button.setEnabled(len(self.rows) > 1)

    def _register(self) -> None:
        if not self.consent.isChecked():
            self._show_error("개인정보 수집 및 이용 동의가 필요합니다.")
            return
        try:
            entered = [row.input.text().strip() for row in self.rows]
            if not any(entered):
                raise ValueError("전화번호를 하나 이상 입력해 주세요.")
            if any(not value for value in entered):
                raise ValueError("비어 있는 연락처 입력칸을 삭제하거나 입력해 주세요.")
            self.phone_numbers = list(
                dict.fromkeys(normalize_phone(value) for value in entered)
            )
        except ValueError as exc:
            self._show_error(str(exc))
            return
        self.accept()

    def _show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.setVisible(True)
