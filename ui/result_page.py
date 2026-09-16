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
        self._actions_enabled = True
        layout = QVBoxLayout(self)
        layout.setContentsMargins(80, 30, 80, 40)
        layout.setSpacing(18)

        title = QLabel("촬영 완료!")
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
        self.receive_button = QPushButton("연락처로 받기")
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
        self.set_actions_enabled(True)

    def set_result(self, path: Path, layout_name: str) -> None:
        pixmap = QPixmap(str(path))
        self._result_path = path
        self._pixmap = pixmap
        self.status_label.setText(
            f"사진이 안전하게 저장되었습니다  ·  {layout_name}"
        )
        self.print_status.clear()
        self.delivery_status.clear()
        self.selected_print_copies = 1
        self.set_actions_enabled(True)
        self._update_copy_controls()
        self._refresh_preview()

    def set_max_print_copies(self, maximum: int) -> None:
        self.max_print_copies = max(1, int(maximum))
        self.selected_print_copies = min(
            self.selected_print_copies, self.max_print_copies
        )
        self._update_copy_controls()

    def decrease_copies(self) -> None:
        if self._actions_enabled and self.selected_print_copies > 1:
            self.selected_print_copies -= 1
            self._update_copy_controls()

    def increase_copies(self) -> None:
        if (
            self._actions_enabled
            and self.selected_print_copies < self.max_print_copies
        ):
            self.selected_print_copies += 1
            self._update_copy_controls()

    def set_actions_enabled(self, enabled: bool) -> None:
        self._actions_enabled = enabled
        self.retake_button.setEnabled(enabled)
        self.print_button.setEnabled(enabled)
        self.receive_button.setEnabled(enabled)
        self._update_copy_controls()

    def begin_print(self) -> None:
        self.set_actions_enabled(False)
        self.print_status.setText(f"{self.selected_print_copies}장 인쇄 중…")

    def finish_print(self, mock: bool, copies: int) -> None:
        suffix = " (개발 모드)" if mock else ""
        self.print_status.setText(f"{copies}장 인쇄가 완료되었습니다{suffix}")
        self._actions_enabled = False
        self.retake_button.setEnabled(True)
        self.receive_button.setEnabled(True)
        self.print_button.setEnabled(False)
        self._update_copy_controls()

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
            and self.selected_print_copies < self.max_print_copies
        )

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
