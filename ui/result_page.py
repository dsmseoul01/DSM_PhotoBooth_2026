from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class ResultPage(QWidget):
    retake_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._pixmap = QPixmap()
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

        self.path_label = QLabel()
        self.path_label.setObjectName("subtitle")
        self.path_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.path_label.setWordWrap(True)

        buttons = QHBoxLayout()
        retake = QPushButton("다시 찍기")
        retake.setObjectName("secondary")
        retake.clicked.connect(self.retake_requested)
        self.print_button = QPushButton("인쇄하기 (다음 단계)")
        self.print_button.setEnabled(False)
        buttons.addWidget(retake)
        buttons.addWidget(self.print_button)

        layout.addWidget(title)
        layout.addWidget(self.preview, 1)
        layout.addWidget(self.path_label)
        layout.addLayout(buttons)

    def set_result(self, path: Path) -> None:
        pixmap = QPixmap(str(path))
        self._pixmap = pixmap
        self.path_label.setText(f"안전하게 저장되었습니다\n{path}")
        self._refresh_preview()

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
