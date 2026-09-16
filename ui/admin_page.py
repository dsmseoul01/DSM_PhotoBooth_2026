from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class AdminPage(QWidget):
    save_requested = Signal(int, int, int, int)
    cancel_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(120, 55, 120, 55)
        outer.setSpacing(24)

        title = QLabel("관리자 설정")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle = QLabel("행사 운영 중 필요한 값만 변경할 수 있습니다")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        panel = QWidget()
        panel.setObjectName("settingsPanel")
        form = QFormLayout(panel)
        form.setContentsMargins(45, 40, 45, 40)
        form.setHorizontalSpacing(35)
        form.setVerticalSpacing(24)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.first_countdown_spin = self._spin_box(3, 15, "초")
        self.countdown_spin = self._spin_box(3, 10, "초")
        self.capture_count_spin = self._spin_box(4, 8, "장")
        self.max_print_copies_spin = self._spin_box(1, 8, "장")
        form.addRow("첫 촬영 카운트다운", self.first_countdown_spin)
        form.addRow("이후 촬영 카운트다운", self.countdown_spin)
        form.addRow("실제 촬영 장수", self.capture_count_spin)
        form.addRow("최대 인쇄 가능 매수", self.max_print_copies_spin)

        note = QLabel("촬영 후 항상 최종 사진 4장과 배치 순서를 선택합니다.")
        note.setObjectName("settingsNote")
        note.setWordWrap(True)
        self.error_label = QLabel()
        self.error_label.setObjectName("error")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.hide()

        buttons = QHBoxLayout()
        cancel = QPushButton("취소")
        cancel.setObjectName("secondary")
        cancel.clicked.connect(self.cancel_requested)
        save = QPushButton("저장")
        save.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(save)

        outer.addWidget(title)
        outer.addWidget(subtitle)
        outer.addWidget(panel, 1)
        outer.addWidget(note)
        outer.addWidget(self.error_label)
        outer.addLayout(buttons)

    @staticmethod
    def _spin_box(minimum: int, maximum: int, suffix: str) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setSuffix(f" {suffix}")
        spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return spin

    def set_values(
        self,
        first_countdown_seconds: int,
        countdown_seconds: int,
        capture_count: int,
        max_print_copies: int,
    ) -> None:
        self.first_countdown_spin.setValue(first_countdown_seconds)
        self.countdown_spin.setValue(countdown_seconds)
        self.capture_count_spin.setValue(capture_count)
        self.max_print_copies_spin.setValue(max_print_copies)
        self.show_error("")

    def show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))

    def _save(self) -> None:
        self.save_requested.emit(
            self.first_countdown_spin.value(),
            self.countdown_spin.value(),
            self.capture_count_spin.value(),
            self.max_print_copies_spin.value(),
        )
