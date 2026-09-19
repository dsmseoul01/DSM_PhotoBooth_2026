from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.fonts import load_allura_font
from camera.base import CameraState


class WaitingPage(QWidget):
    start_requested = Signal()
    admin_requested = Signal()
    camera_refresh_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._start_enabled = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(64, 42, 64, 36)
        layout.setSpacing(0)

        admin_row = QHBoxLayout()
        admin_row.addStretch(1)
        self.admin_button = QPushButton("관리자")
        self.admin_button.setObjectName("adminButton")
        self.admin_button.clicked.connect(self.admin_requested)
        admin_row.addWidget(self.admin_button)

        self.title = QLabel("DSM Seoul1 Photo Booth")
        self.title.setObjectName("waitingTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setProperty("alluraFont", bool(load_allura_font()))
        self.subtitle = QLabel("2026 친구초청예배")
        self.subtitle.setObjectName("waitingSubtitle")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.start_prompt = QLabel("화면을 터치해 시작하세요")
        self.start_prompt.setObjectName("waitingPrompt")
        self.start_prompt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._prompt_opacity = QGraphicsOpacityEffect(self.start_prompt)
        self.start_prompt.setGraphicsEffect(self._prompt_opacity)
        self._prompt_pulse = QPropertyAnimation(self._prompt_opacity, b"opacity", self)
        self._prompt_pulse.setDuration(1800)
        self._prompt_pulse.setKeyValueAt(0.0, 1.0)
        self._prompt_pulse.setKeyValueAt(0.5, 0.58)
        self._prompt_pulse.setKeyValueAt(1.0, 1.0)
        self._prompt_pulse.setEasingCurve(QEasingCurve.Type.InOutSine)
        self._prompt_pulse.setLoopCount(-1)
        self._prompt_pulse.start()
        for label in (self.title, self.subtitle, self.start_prompt):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        self.camera_status = QLabel()
        self.camera_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.printer_status = QLabel()
        self.printer_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label = QLabel()
        self.error_label.setObjectName("error")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.setWordWrap(True)
        self.error_label.hide()
        for label in (self.camera_status, self.printer_status, self.error_label):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        layout.addLayout(admin_row)
        layout.addStretch(1)
        layout.addWidget(self.title)
        layout.addSpacing(16)
        layout.addWidget(self.subtitle)
        layout.addSpacing(36)
        layout.addWidget(self.start_prompt)
        layout.addStretch(1)
        layout.addWidget(self.error_label)
        layout.addSpacing(18)
        statuses = QHBoxLayout()
        statuses.setSpacing(28)
        statuses.addStretch(1)
        statuses.addWidget(self.camera_status)
        statuses.addWidget(self.printer_status)
        self.camera_refresh_button = QPushButton("카메라 다시 확인")
        self.camera_refresh_button.setObjectName("quietButton")
        self.camera_refresh_button.clicked.connect(self.camera_refresh_requested)
        self.camera_refresh_button.hide()
        statuses.addWidget(self.camera_refresh_button)
        statuses.addStretch(1)
        layout.addLayout(statuses)

    def set_camera_status(self, connected: bool, mock: bool = False) -> None:
        self.set_camera_state(
            CameraState.READY if connected else CameraState.DISCONNECTED,
            mock,
        )

    def set_camera_state(self, state: CameraState, mock: bool = False) -> None:
        suffix = " · 개발" if mock else ""
        if state is CameraState.INITIALIZING:
            text, object_name, enabled = "카메라  · 준비 중...", "statusPending", False
        elif state is CameraState.READY:
            text, object_name, enabled = f"카메라  ● 연결됨{suffix}", "statusOk", True
        elif state is CameraState.ERROR:
            text, object_name, enabled = "카메라  ● 오류", "statusBad", False
        else:
            text, object_name, enabled = "카메라  ● 연결 안 됨", "statusBad", False
        self.camera_status.setText(text)
        self.camera_status.setObjectName(object_name)
        self.camera_status.style().unpolish(self.camera_status)
        self.camera_status.style().polish(self.camera_status)
        self._start_enabled = enabled
        self.start_prompt.setProperty("startEnabled", enabled)
        self.start_prompt.style().unpolish(self.start_prompt)
        self.start_prompt.style().polish(self.start_prompt)

    def set_camera_preparing(self) -> None:
        self.set_camera_state(CameraState.INITIALIZING)

    def set_printer_status(self, connected: bool, mock: bool = False) -> None:
        suffix = " · 개발" if mock else ""
        self.printer_status.setText(
            f"프린터  ● {'연결됨' if connected else '연결 안 됨'}{suffix}"
        )
        self.printer_status.setObjectName("statusOk" if connected else "statusBad")
        self.printer_status.style().unpolish(self.printer_status)
        self.printer_status.style().polish(self.printer_status)

    def show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))

    def request_start(self) -> bool:
        if not self._start_enabled:
            return False
        self.start_requested.emit()
        return True

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.request_start():
            event.accept()
            return
        super().mouseReleaseEvent(event)
