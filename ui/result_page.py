from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class ResultPage(QWidget):
    retake_requested = Signal()
    print_requested = Signal()
    receive_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._pixmap = QPixmap()
        self._result_path: Path | None = None
        self.selected_print_copies = 1
        self.max_print_copies = 1
        self.total_printed_copies = 0
        self._actions_enabled = True
        layout = QVBoxLayout(self)
        layout.setContentsMargins(80, 30, 80, 40)
        layout.setSpacing(18)

        title = QLabel("사진 완성!")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview = QLabel("결과 이미지")
        self.preview.setObjectName("resultPreview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(320, 420)

        self.status_label = QLabel("사진이 안전하게 저장되었습니다")
        self.status_label.setObjectName("subtitle")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.print_status = QLabel()
        self.print_status.setObjectName("printStatus")
        self.print_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.delivery_status = QLabel()
        self.delivery_status.setObjectName("deliveryStatus")
        self.delivery_status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        copy_controls = QHBoxLayout()
        copy_controls.addStretch(1)
        copy_title = QLabel("인쇄 매수")
        copy_title.setObjectName("copyTitle")
        self.minus_button = QPushButton("−")
        self.minus_button.setObjectName("copyButton")
        self.minus_button.clicked.connect(self.decrease_copies)
        self.copy_count_label = QLabel("1")
        self.copy_count_label.setObjectName("copyCount")
        self.copy_count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.plus_button = QPushButton("+")
        self.plus_button.setObjectName("copyButton")
        self.plus_button.clicked.connect(self.increase_copies)
        copy_controls.addWidget(copy_title)
        copy_controls.addSpacing(12)
        copy_controls.addWidget(self.minus_button)
        copy_controls.addWidget(self.copy_count_label)
        copy_controls.addWidget(self.plus_button)
        copy_controls.addStretch(1)

        receive_actions = QHBoxLayout()
        receive_actions.addStretch(1)
        self.receive_button = QPushButton("연락처로 사진 받기")
        self.receive_button.setObjectName("compactSecondary")
        self.receive_button.clicked.connect(self.receive_requested)
        receive_actions.addWidget(self.receive_button)
        receive_actions.addStretch(1)

        buttons = QHBoxLayout()
        self.retake_button = QPushButton("처음으로")
        self.retake_button.setObjectName("secondary")
        self.retake_button.clicked.connect(self.retake_requested)
        self.print_button = QPushButton("인쇄하기")
        self.print_button.clicked.connect(self.print_requested)
        buttons.addWidget(self.retake_button)
        buttons.addWidget(self.print_button)

        layout.addWidget(title)
        layout.addWidget(self.preview, 1)
        layout.addWidget(self.status_label)
        layout.addLayout(receive_actions)
        layout.addLayout(copy_controls)
        layout.addWidget(self.print_status)
        layout.addWidget(self.delivery_status)
        layout.addLayout(buttons)
        self._update_copy_controls()

    def reset(self) -> None:
        self._pixmap = QPixmap()
        self._result_path = None
        self.preview.setPixmap(QPixmap())
        self.preview.setText("결과 이미지")
        self.status_label.setText("사진이 안전하게 저장되었습니다")
        self.print_status.clear()
        self.delivery_status.clear()
        self.selected_print_copies = 1
        self.total_printed_copies = 0
        self._set_print_button_mode(False)
        self.set_actions_enabled(True)

    def set_result(self, path: Path, layout_name: str) -> None:
        pixmap = QPixmap(str(path))
        self._result_path = path
        self._pixmap = pixmap
        self.status_label.setText("사진이 안전하게 저장되었습니다")
        self.print_status.clear()
        self.delivery_status.clear()
        self.selected_print_copies = 1
        self.total_printed_copies = 0
        self._set_print_button_mode(False)
        self.set_actions_enabled(True)
        self._update_copy_controls()
        self._refresh_preview()

    def set_max_print_copies(self, maximum: int) -> None:
        self.max_print_copies = max(1, int(maximum))
        self.selected_print_copies = min(
            self.selected_print_copies, max(1, self.remaining_print_copies)
        )
        self._update_copy_controls()

    @property
    def remaining_print_copies(self) -> int:
        return max(0, self.max_print_copies - self.total_printed_copies)

    @property
    def is_reprint(self) -> bool:
        return self.total_printed_copies > 0

    def can_print_selected_copies(self) -> bool:
        return 1 <= self.selected_print_copies <= self.remaining_print_copies

    @staticmethod
    def print_confirmation_text(copies: int) -> str:
        return f"선택한 수량 {copies}장을 인쇄합니다."

    def reprint_confirmation_text(self, copies: int) -> str:
        projected_total = self.total_printed_copies + copies
        return (
            f"동일한 사진을 {copies}장 더 인쇄합니다.\n"
            f"이번 세션 누적 {projected_total} / {self.max_print_copies}장"
        )

    def decrease_copies(self) -> None:
        if self._actions_enabled and self.selected_print_copies > 1:
            self.selected_print_copies -= 1
            self._update_copy_controls()

    def increase_copies(self) -> None:
        if (
            self._actions_enabled
            and self.selected_print_copies < self.remaining_print_copies
        ):
            self.selected_print_copies += 1
            self._update_copy_controls()

    def set_actions_enabled(self, enabled: bool) -> None:
        self._actions_enabled = enabled
        self.retake_button.setEnabled(enabled)
        self.print_button.setEnabled(enabled and self.can_print_selected_copies())
        self.receive_button.setEnabled(enabled)
        self._update_copy_controls()

    def begin_print(self) -> None:
        self.set_actions_enabled(False)
        action = "재인쇄" if self.is_reprint else "인쇄"
        self.print_status.setText(f"{self.selected_print_copies}장 {action} 중…")

    def finish_print(self, mock: bool, copies: int) -> None:
        was_reprint = self.is_reprint
        self.total_printed_copies += copies
        suffix = " (개발 모드)" if mock else ""
        action = "재인쇄" if was_reprint else "인쇄"
        self.print_status.setText(
            f"{copies}장 {action}가 완료되었습니다{suffix}"
            f"  ·  누적 {self.total_printed_copies} / {self.max_print_copies}장"
        )
        self._set_print_button_mode(True)
        self.selected_print_copies = min(
            self.selected_print_copies, max(1, self.remaining_print_copies)
        )
        self.set_actions_enabled(True)

    def fail_print(self, message: str) -> None:
        self.print_status.setText(message)
        self.set_actions_enabled(True)

    def show_delivery_complete(self) -> None:
        self.delivery_status.setText("사진 전달 신청이 완료되었습니다")

    def _update_copy_controls(self) -> None:
        self.copy_count_label.setText(str(self.selected_print_copies))
        self.minus_button.setEnabled(
            self._actions_enabled and self.selected_print_copies > 1
        )
        self.plus_button.setEnabled(
            self._actions_enabled
            and self.selected_print_copies < self.remaining_print_copies
        )
        self.print_button.setEnabled(
            self._actions_enabled and self.can_print_selected_copies()
        )

    def _set_print_button_mode(self, reprint: bool) -> None:
        self.print_button.setText("재인쇄" if reprint else "인쇄하기")
        self.print_button.setObjectName("secondary" if reprint else "")
        self.retake_button.setObjectName("" if reprint else "secondary")
        for button in (self.retake_button, self.print_button):
            button.style().unpolish(button)
            button.style().polish(button)

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt method name)
        super().resizeEvent(event)
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        if self._pixmap.isNull():
            return
        self.preview.setPixmap(
            self._pixmap.scaled(
                self.preview.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
