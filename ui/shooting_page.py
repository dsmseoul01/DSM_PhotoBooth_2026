from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class ShootingPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(80, 50, 80, 50)

        self.preview = QLabel("카메라를 보고 포즈를 준비해 주세요")
        self.preview.setObjectName("preview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.countdown = QLabel("8")
        self.countdown.setObjectName("countdown")
        self.countdown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress = QLabel("1 / 4")
        self.progress.setObjectName("progress")
        self.progress.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message = QLabel("잠시 후 촬영합니다")
        self.message.setObjectName("subtitle")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.preview, 1)
        layout.addWidget(self.countdown)
        layout.addWidget(self.progress)
        layout.addWidget(self.message)

    def update_countdown(self, remaining: int, current: int, total: int) -> None:
        self.countdown.setText(str(remaining))
        self.progress.setText(f"{current} / {total}")
        self.message.setText("찰칵!" if remaining == 0 else "포즈를 준비해 주세요")

    def show_processing(self) -> None:
        self.countdown.setText("✓")
        self.message.setText("사진을 저장하고 있어요")
