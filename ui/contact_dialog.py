from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.contact_repository import normalize_phone


def format_phone_number(digits: str) -> str:
    clean = "".join(character for character in digits if character in "0123456789")[
        :11
    ]
    if len(clean) <= 3:
        return clean
    if len(clean) <= 7:
        return f"{clean[:3]}-{clean[3:]}"
    return f"{clean[:3]}-{clean[3:7]}-{clean[7:]}"


class PhoneLineEdit(QLineEdit):
    activated = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("contactInput")
        self.setPlaceholderText("010-1234-5678")
        self.setMaxLength(13)
        self.setInputMethodHints(Qt.InputMethodHint.ImhDigitsOnly)
        self.textEdited.connect(self._format_user_input)

    def digits(self) -> str:
        return "".join(
            character for character in self.text() if character in "0123456789"
        )[:11]

    def set_digits(self, digits: str) -> None:
        self.setText(format_phone_number(digits))
        self.setCursorPosition(len(self.text()))

    def append_digit(self, digit: str) -> None:
        if digit in "0123456789" and len(self.digits()) < 11:
            self.set_digits(self.digits() + digit)

    def remove_last_digit(self) -> None:
        self.set_digits(self.digits()[:-1])

    def focusInEvent(self, event) -> None:  # noqa: N802
        super().focusInEvent(event)
        self.activated.emit()

    def _format_user_input(self, value: str) -> None:
        formatted = format_phone_number(value)
        if self.text() != formatted:
            self.setText(formatted)
        self.setCursorPosition(len(self.text()))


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
    activated = Signal(object)

    def __init__(self) -> None:
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.input = PhoneLineEdit()
        self.input.activated.connect(lambda: self.activated.emit(self))
        self.delete_button = QPushButton("삭제")
        self.delete_button.setObjectName("contactDeleteButton")
        self.delete_button.clicked.connect(lambda: self.remove_requested.emit(self))
        layout.addWidget(self.input, 1)
        layout.addWidget(self.delete_button)


class ContactDialog(QDialog):
    MAX_CONTACTS = 4
    KEYPAD_BUTTON_SIZE = (104, 68)
    KEYPAD_SPACING = 10

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.phone_numbers: list[str] = []
        self.rows: list[ContactRow] = []
        self._active_row: ContactRow | None = None
        self.keypad_buttons: dict[str, QPushButton] = {}
        self.setWindowTitle("연락처로 받기")
        self.setModal(True)
        self.setMinimumWidth(900)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 30, 34, 30)
        layout.setSpacing(16)
        title = QLabel("사진을 받을 연락처를 입력해 주세요")
        title.setObjectName("contactTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rows_host = QVBoxLayout()
        self.rows_host.setSpacing(10)
        self.add_button = QPushButton("+ 다른 연락처 추가")
        self.add_button.setObjectName("secondary")
        self.add_button.setProperty("contactAddButton", True)
        self.add_button.clicked.connect(self.add_contact_row)
        self.consent = ConsentCheckBox(
            "사진 전달을 위한 개인정보 수집 및 이용에 동의합니다."
        )
        self.error_label = QLabel()
        self.error_label.setObjectName("error")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.hide()

        self.keypad_host = QWidget()
        keypad = QGridLayout(self.keypad_host)
        keypad.setContentsMargins(0, 0, 0, 0)
        keypad.setHorizontalSpacing(self.KEYPAD_SPACING)
        keypad.setVerticalSpacing(self.KEYPAD_SPACING)
        keypad_items = (
            ("1", 0, 0, "digit"),
            ("2", 0, 1, "digit"),
            ("3", 0, 2, "digit"),
            ("4", 1, 0, "digit"),
            ("5", 1, 1, "digit"),
            ("6", 1, 2, "digit"),
            ("7", 2, 0, "digit"),
            ("8", 2, 1, "digit"),
            ("9", 2, 2, "digit"),
            ("지우기", 3, 0, "clear"),
            ("0", 3, 1, "digit"),
            ("←", 3, 2, "backspace"),
        )
        for label, row_index, column_index, action in keypad_items:
            button = QPushButton(label)
            button.setObjectName(
                "keypadButton" if action == "digit" else "keypadActionButton"
            )
            button.setFixedSize(*self.KEYPAD_BUTTON_SIZE)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if action == "digit":
                button.clicked.connect(
                    lambda checked=False, digit=label: self._append_digit(digit)
                )
            elif action == "clear":
                button.clicked.connect(self._clear_active_input)
            else:
                button.clicked.connect(self._backspace_active_input)
            keypad.addWidget(button, row_index, column_index)
            self.keypad_buttons[label] = button
        keypad_width = self.KEYPAD_BUTTON_SIZE[0] * 3 + self.KEYPAD_SPACING * 2
        keypad_height = self.KEYPAD_BUTTON_SIZE[1] * 4 + self.KEYPAD_SPACING * 3
        self.keypad_host.setFixedSize(keypad_width, keypad_height)

        input_panel = QVBoxLayout()
        input_panel.setSpacing(12)
        input_panel.addLayout(self.rows_host)
        input_panel.addWidget(self.add_button)
        input_panel.addStretch(1)
        input_panel.addWidget(self.consent)
        input_panel.addWidget(self.error_label)

        content = QHBoxLayout()
        content.setSpacing(24)
        content.addLayout(input_panel, 1)
        content.addWidget(
            self.keypad_host,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight,
        )

        buttons = QHBoxLayout()
        cancel = QPushButton("취소")
        cancel.setObjectName("secondary")
        cancel.clicked.connect(self.reject)
        register = QPushButton("등록")
        register.clicked.connect(self._register)
        buttons.addWidget(cancel)
        buttons.addWidget(register)

        layout.addWidget(title)
        layout.addLayout(content, 1)
        layout.addLayout(buttons)
        self.add_contact_row()

    def add_contact_row(self) -> None:
        if len(self.rows) >= self.MAX_CONTACTS:
            return
        row = ContactRow()
        row.remove_requested.connect(self.remove_contact_row)
        row.activated.connect(self._set_active_row)
        self.rows.append(row)
        self.rows_host.addWidget(row)
        self._refresh_controls()
        self._set_active_row(row)

    def remove_contact_row(self, row: ContactRow) -> None:
        if len(self.rows) <= 1 or row not in self.rows:
            return
        was_active = row is self._active_row
        self.rows.remove(row)
        self.rows_host.removeWidget(row)
        row.deleteLater()
        if was_active:
            self._set_active_row(self.rows[-1])
        self._refresh_controls()

    def _set_active_row(self, active_row: ContactRow) -> None:
        if active_row not in self.rows:
            return
        self._active_row = active_row
        for row in self.rows:
            is_active = row is active_row
            row.input.setProperty("contactActive", is_active)
            row.input.style().unpolish(row.input)
            row.input.style().polish(row.input)
        active_row.input.setFocus(Qt.FocusReason.OtherFocusReason)

    def _append_digit(self, digit: str) -> None:
        if self._active_row is not None:
            self._active_row.input.append_digit(digit)

    def _backspace_active_input(self) -> None:
        if self._active_row is not None:
            self._active_row.input.remove_last_digit()

    def _clear_active_input(self) -> None:
        if self._active_row is not None:
            self._active_row.input.clear()

    def _refresh_controls(self) -> None:
        self.add_button.setVisible(len(self.rows) < self.MAX_CONTACTS)
        for row in self.rows:
            row.delete_button.setEnabled(len(self.rows) > 1)

    def _register(self) -> None:
        if not self.consent.isChecked():
            self._show_error("⚠️ 개인정보 수집 및 이용 동의가 필요합니다.")
            return
        try:
            entered = [row.input.digits() for row in self.rows]
            entered = [number for number in entered if number]
            if not entered:
                raise ValueError("전화번호를 하나 이상 입력해 주세요.")
            if any(
                len(number) != 11 or not number.startswith("010")
                for number in entered
            ):
                raise ValueError("010으로 시작하는 11자리 휴대폰 번호를 입력해 주세요.")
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
