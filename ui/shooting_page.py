from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class AspectRatioPreview(QWidget):
    """Keeps a clean 3:2 area ready for the future EOS 80D live view."""

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(360, 240)
        self.preview = QFrame(self)
        self.preview.setObjectName("preview")
        preview_layout = QVBoxLayout(self.preview)
        label = QLabel("CAMERA PREVIEW")
        label.setObjectName("previewPlaceholder")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_layout.addWidget(label)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(900, 600)

    def resizeEvent(self, event) -> None:  # noqa: N802
        width = self.width()
        height = int(width * 2 / 3)
        if height > self.height():
            height = self.height()
            width = int(height * 3 / 2)
        self.preview.setGeometry(
            (self.width() - width) // 2,
            (self.height() - height) // 2,
            width,
            height,
        )
        super().resizeEvent(event)


class ShootingPage(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        capture_row = QHBoxLayout()
        capture_row.setSpacing(18)
        self.countdown = QLabel("8")
        self.countdown.setObjectName("sideCountdown")
        self.countdown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress = QLabel("1 / 4")
        self.progress.setObjectName("sideProgress")
        self.progress.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress.setFixedWidth(120)
        self.countdown.setFixedWidth(170)
        self.preview = AspectRatioPreview()
        capture_row.addWidget(self.progress)
        capture_row.addWidget(self.preview, 1)
        capture_row.addWidget(self.countdown)

        self.message = QLabel("카메라를 봐주세요")
        self.message.setObjectName("subtitle")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addLayout(capture_row, 1)
        layout.addWidget(self.message)

    def update_countdown(self, remaining: int, current: int, total: int) -> None:
        self.countdown.setText(str(remaining))
        self.progress.setText(f"{current} / {total}")
        self.message.setText("찰칵!" if remaining == 0 else "카메라를 봐주세요")

    def show_processing(self) -> None:
        self.countdown.setText("·")
        self.message.setText("사진을 저장하고 있어요")
