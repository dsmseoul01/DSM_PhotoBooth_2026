from __future__ import annotations

from math import gcd

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap, QTransform
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class AspectRatioPreview(QWidget):
    """Displays only a centered, optionally mirrored Live View crop."""

    def __init__(self, live_view_mirror: bool = True) -> None:
        super().__init__()
        self.live_view_mirror = live_view_mirror
        self.setMinimumSize(360, 240)
        self.preview = QFrame(self)
        self.preview.setObjectName("preview")
        preview_layout = QVBoxLayout(self.preview)
        self.label = QLabel("CAMERA PREVIEW")
        self.label.setObjectName("previewPlaceholder")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_layout.addWidget(self.label)
        self._live_pixmap: QPixmap | None = None
        self._crop_aspect: tuple[int, int] | None = None

    def set_crop_aspect(self, width: int, height: int) -> None:
        if width <= 0 or height <= 0:
            raise ValueError("Live View crop 비율은 양수여야 합니다.")
        divisor = gcd(width, height)
        self._crop_aspect = (width // divisor, height // divisor)
        self._update_preview_geometry()
        self.updateGeometry()

    def set_live_view_frame(self, jpeg: bytes) -> None:
        pixmap = QPixmap()
        if not pixmap.loadFromData(jpeg, "JPEG"):
            return
        if self._crop_aspect is not None:
            aspect_width, aspect_height = self._crop_aspect
            factor = min(
                pixmap.width() // aspect_width,
                pixmap.height() // aspect_height,
            )
            if factor:
                crop_width = aspect_width * factor
                crop_height = aspect_height * factor
                pixmap = pixmap.copy(
                    (pixmap.width() - crop_width) // 2,
                    (pixmap.height() - crop_height) // 2,
                    crop_width,
                    crop_height,
                )
        if self.live_view_mirror:
            pixmap = pixmap.transformed(
                QTransform().scale(-1, 1),
                Qt.TransformationMode.FastTransformation,
            )
        self._live_pixmap = pixmap
        self._render_frame()

    def clear_live_view(self) -> None:
        self._live_pixmap = None
        self.label.clear()
        self.label.setText("CAMERA PREVIEW")

    def _render_frame(self) -> None:
        if self._live_pixmap is None:
            return
        self.label.setPixmap(self._live_pixmap.scaled(
            self.label.size(), Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(900, 600)

    def resizeEvent(self, event) -> None:  # noqa: N802
        self._update_preview_geometry()
        super().resizeEvent(event)

    def _update_preview_geometry(self) -> None:
        aspect_width, aspect_height = self._crop_aspect or (3, 2)
        width = self.width()
        height = int(width * aspect_height / aspect_width)
        if height > self.height():
            height = self.height()
            width = int(height * aspect_width / aspect_height)
        self.preview.setGeometry(
            (self.width() - width) // 2,
            (self.height() - height) // 2,
            width,
            height,
        )
        self._render_frame()


class ShootingPage(QWidget):
    home_requested = Signal()
    retry_requested = Signal()

    def __init__(self, live_view_mirror: bool = True) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)

        capture_row = QHBoxLayout()
        capture_row.setSpacing(18)
        self.countdown = QLabel("8")
        self.countdown.setObjectName("sideCountdown")
        self.countdown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress_caption = QLabel("촬영 횟수")
        self.progress_caption.setObjectName("progressCaption")
        self.progress_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.progress = QLabel("1 / 4")
        self.progress.setObjectName("sideProgress")
        self.progress.setAlignment(Qt.AlignmentFlag.AlignCenter)
        progress_panel = QWidget()
        progress_panel.setFixedWidth(120)
        progress_layout = QVBoxLayout(progress_panel)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.setSpacing(5)
        progress_layout.addStretch(1)
        progress_layout.addWidget(self.progress_caption)
        progress_layout.addWidget(self.progress)
        progress_layout.addStretch(1)
        self.countdown.setFixedWidth(170)
        progress_side = QWidget()
        progress_side.setFixedWidth(self.countdown.width())
        progress_side_layout = QHBoxLayout(progress_side)
        progress_side_layout.setContentsMargins(0, 0, 0, 0)
        progress_side_layout.setSpacing(0)
        progress_side_layout.addWidget(progress_panel)
        progress_side_layout.addStretch(1)
        self.preview = AspectRatioPreview(live_view_mirror=live_view_mirror)
        capture_row.addWidget(progress_side)
        capture_row.addWidget(self.preview, 1)
        capture_row.addWidget(self.countdown)

        self.message = QLabel("카메라를 봐주세요")
        self.message.setObjectName("subtitle")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)

        bottom_row = QHBoxLayout()
        self.home_button = QPushButton("처음으로")
        self.home_button.setObjectName("quietButton")
        self.home_button.setFixedWidth(110)
        self.home_button.clicked.connect(self.home_requested)
        balance = QWidget()
        balance.setFixedWidth(110)
        retry_layout = QVBoxLayout(balance)
        retry_layout.setContentsMargins(0, 0, 0, 0)
        self.retry_button = QPushButton("다시 시도")
        self.retry_button.setObjectName("quietButton")
        self.retry_button.clicked.connect(self.retry_requested)
        retry_layout.addWidget(self.retry_button)
        self.retry_button.hide()
        bottom_row.addWidget(self.home_button)
        bottom_row.addWidget(self.message, 1)
        bottom_row.addWidget(balance)

        layout.addLayout(capture_row, 1)
        layout.addLayout(bottom_row)

    def update_countdown(self, remaining: int, current: int, total: int) -> None:
        self.retry_button.hide()
        self.countdown.setText(str(remaining))
        self.progress.setText(f"{current} / {total}")
        self.message.setText("찰칵!" if remaining == 0 else "카메라를 봐주세요")

    def show_initial_focus(self, total: int) -> None:
        self.retry_button.hide()
        self.countdown.setText("·")
        self.progress.setText(f"1 / {total}")
        self.message.setText("초점을 맞추고 있어요")

    def show_processing(self) -> None:
        self.countdown.setText("·")
        self.message.setText("사진을 저장하고 있어요")

    def show_capture_error(self, message: str) -> None:
        self.countdown.setText("!")
        self.message.setText(message)
        self.home_button.setEnabled(True)
        self.retry_button.show()

    def set_home_enabled(self, enabled: bool) -> None:
        self.home_button.setEnabled(enabled)
        if not enabled:
            self.message.setText("촬영을 안전하게 중단하고 있어요")
