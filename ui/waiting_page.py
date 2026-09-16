from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class WaitingPage(QWidget):
    start_requested = Signal()
    admin_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(80, 50, 80, 50)
        layout.setSpacing(26)

        admin_row = QHBoxLayout()
        admin_row.addStretch(1)
        self.admin_button = QPushButton("관리자")
        self.admin_button.setObjectName("adminButton")
        self.admin_button.clicked.connect(self.admin_requested)
        admin_row.addWidget(self.admin_button)

        title = QLabel("DSM PHOTO BOOTH")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle = QLabel("2026 친구초청예배")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        preview = QLabel("CAMERA PREVIEW\n\nLive View는 실제 카메라 연동 단계에서 추가됩니다.")
        preview.setObjectName("preview")
        preview.setMinimumHeight(340)
        preview.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.start_button = QPushButton("촬영 시작")
        self.start_button.clicked.connect(self.start_requested)
        self.camera_status = QLabel()
        self.camera_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.printer_status = QLabel()
        self.printer_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label = QLabel()
        self.error_label.setObjectName("error")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.hide()

        layout.addLayout(admin_row)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(preview, 1)
        layout.addWidget(self.error_label)
        layout.addWidget(self.start_button)
        statuses = QHBoxLayout()
        statuses.addWidget(self.camera_status)
        statuses.addWidget(self.printer_status)
        layout.addLayout(statuses)

    def set_camera_status(self, connected: bool, mock: bool = False) -> None:
        suffix = " (개발 모드)" if mock else ""
        self.camera_status.setText(
            f"카메라  ● {'연결됨' if connected else '연결 안 됨'}{suffix}"
        )
        self.camera_status.setObjectName("statusOk" if connected else "statusBad")
        self.camera_status.style().unpolish(self.camera_status)
        self.camera_status.style().polish(self.camera_status)
        self.start_button.setEnabled(connected)

    def set_printer_status(self, connected: bool, mock: bool = False) -> None:
        suffix = " (개발 모드)" if mock else ""
        self.printer_status.setText(
            f"프린터  ● {'연결됨' if connected else '연결 안 됨'}{suffix}"
        )
        self.printer_status.setObjectName("statusOk" if connected else "statusBad")
        self.printer_status.style().unpolish(self.printer_status)
        self.printer_status.style().polish(self.printer_status)

    def show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))
