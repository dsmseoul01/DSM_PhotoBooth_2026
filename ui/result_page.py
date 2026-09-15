from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class ResultPage(QWidget):
    retake_requested = Signal()
    print_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._pixmap = QPixmap()
        self._result_path: Path | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(80, 30, 80, 40)
        layout.setSpacing(18)

        title = QLabel("촬영 완료!")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview = QLabel("결과 이미지")
        self.preview.setObjectName("preview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(320, 420)

        self.status_label = QLabel("사진이 안전하게 저장되었습니다")
        self.status_label.setObjectName("subtitle")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.print_status = QLabel()
        self.print_status.setObjectName("printStatus")
        self.print_status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        buttons = QHBoxLayout()
        self.retake_button = QPushButton("다시 찍기")
        self.retake_button.setObjectName("secondary")
        self.retake_button.clicked.connect(self.retake_requested)
        self.print_button = QPushButton("인쇄하기")
        self.print_button.clicked.connect(self.print_requested)
        buttons.addWidget(self.retake_button)
        buttons.addWidget(self.print_button)

        layout.addWidget(title)
        layout.addWidget(self.preview, 1)
        layout.addWidget(self.status_label)
        layout.addWidget(self.print_status)
        layout.addLayout(buttons)

    def set_result(self, path: Path, layout_name: str) -> None:
        pixmap = QPixmap(str(path))
        self._result_path = path
        self._pixmap = pixmap
        self.status_label.setText(
            f"사진이 안전하게 저장되었습니다  ·  {layout_name}"
        )
        self.print_status.clear()
        self.set_actions_enabled(True)
        self._refresh_preview()

    def set_actions_enabled(self, enabled: bool) -> None:
        self.retake_button.setEnabled(enabled)
        self.print_button.setEnabled(enabled)

    def begin_print(self) -> None:
        self.set_actions_enabled(False)
        self.print_status.setText("인쇄를 준비하고 있습니다…")

    def finish_print(self, mock: bool) -> None:
        suffix = " (개발 모드)" if mock else ""
        self.print_status.setText(f"인쇄가 완료되었습니다{suffix}")
        self.retake_button.setEnabled(True)
        self.print_button.setEnabled(False)

    def fail_print(self, message: str) -> None:
        self.print_status.setText(message)
        self.set_actions_enabled(True)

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
