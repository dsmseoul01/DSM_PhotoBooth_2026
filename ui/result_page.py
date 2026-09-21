from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class ResultPreviewLabel(QLabel):
    """Keeps a portrait print-sized visual weight without stretching its image."""

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(420, 630)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return QSize(240, 360)


class ResultPage(QWidget):
    retake_requested = Signal()
    print_requested = Signal()
    qr_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._pixmap = QPixmap()
        self._result_path: Path | None = None
        self._qr_requested = False
        self._qr_state = "unavailable"
        self._qr_png = b""
        self.selected_print_copies = 1
        self.max_print_copies = 1
        self.total_printed_copies = 0
        self._actions_enabled = True
        layout = QVBoxLayout(self)
        layout.setContentsMargins(48, 30, 48, 38)
        layout.setSpacing(20)

        title = QLabel("사진 완성!")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview = ResultPreviewLabel("결과 이미지")
        self.preview.setObjectName("resultPreview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(240, 360)
        self.preview.setMaximumSize(420, 630)
        self.preview.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.cut_guide_label = QLabel("가운데를 잘라 사용해 주세요.")
        self.cut_guide_label.setObjectName("cutGuide")
        self.cut_guide_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cut_guide_label.hide()

        preview_column = QVBoxLayout()
        preview_column.setContentsMargins(0, 0, 0, 0)
        preview_column.setSpacing(12)
        preview_column.setAlignment(Qt.AlignmentFlag.AlignCenter)
        preview_column.addStretch(1)
        preview_column.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignCenter)
        preview_column.addWidget(self.cut_guide_label)
        preview_column.addStretch(1)

        self.status_label = QLabel("사진이 안전하게 저장되었습니다")
        self.status_label.setObjectName("resultSavedStatus")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setWordWrap(True)
        self.print_status = QLabel()
        self.print_status.setObjectName("printStatus")
        self.print_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.print_status.hide()
        self.delivery_status = QLabel()
        self.delivery_status.setObjectName("deliveryStatus")
        self.delivery_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.delivery_status.setWordWrap(True)

        self.qr_panel = QFrame()
        self.qr_panel.setObjectName("resultQrPanel")
        qr_layout = QVBoxLayout(self.qr_panel)
        qr_layout.setContentsMargins(12, 10, 12, 10)
        qr_layout.setSpacing(6)
        qr_title = QLabel("휴대폰으로 사진 받기")
        qr_title.setObjectName("qrTitle")
        qr_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_image = QLabel()
        self.qr_image.setObjectName("qrImage")
        self.qr_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_image.setFixedSize(180, 180)
        qr_guide = QLabel("사진은 24시간 동안 다운로드할 수 있습니다.")
        qr_guide.setObjectName("qrGuide")
        qr_guide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        qr_guide.setWordWrap(True)
        qr_layout.addWidget(qr_title)
        qr_layout.addWidget(self.qr_image, 0, Qt.AlignmentFlag.AlignCenter)
        qr_layout.addSpacing(12)
        qr_layout.addWidget(qr_guide)
        self.qr_panel.hide()

        copy_controls = QHBoxLayout()
        copy_controls.setSpacing(14)
        copy_controls.addStretch(1)
        copy_title = QLabel("인쇄 매수")
        copy_title.setObjectName("copyTitle")
        copy_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.minus_button = QPushButton("−")
        self.minus_button.setObjectName("copyButton")
        self.minus_button.clicked.connect(self.decrease_copies)
        self.copy_count_label = QLabel("1")
        self.copy_count_label.setObjectName("copyCount")
        self.copy_count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.plus_button = QPushButton("+")
        self.plus_button.setObjectName("copyButton")
        self.plus_button.clicked.connect(self.increase_copies)
        copy_controls.addWidget(self.minus_button)
        copy_controls.addWidget(self.copy_count_label)
        copy_controls.addWidget(self.plus_button)
        copy_controls.addStretch(1)

        receive_actions = QHBoxLayout()
        receive_actions.addStretch(1)
        self.receive_button = QPushButton("사진 QR로 받기")
        self.receive_button.setObjectName("compactSecondary")
        self.receive_button.clicked.connect(self.request_qr)
        receive_actions.addWidget(self.receive_button)
        receive_actions.addStretch(1)

        print_panel = QFrame()
        print_panel.setObjectName("resultPrintPanel")
        print_layout = QVBoxLayout(print_panel)
        print_layout.setContentsMargins(28, 24, 28, 30)
        print_layout.setSpacing(14)
        print_layout.addWidget(copy_title)
        print_layout.addLayout(copy_controls)
        print_layout.addWidget(self.print_status)

        buttons = QHBoxLayout()
        buttons.setSpacing(16)
        self.retake_button = QPushButton("처음으로")
        self.retake_button.setObjectName("secondary")
        self.retake_button.clicked.connect(self.retake_requested)
        self.print_button = QPushButton("인쇄하기")
        self.print_button.clicked.connect(self.print_requested)
        buttons.addWidget(self.retake_button)
        buttons.addWidget(self.print_button)

        action_panel = QFrame()
        action_panel.setObjectName("resultActionPanel")
        action_panel.setMinimumWidth(500)
        action_panel.setMaximumWidth(1160)
        action_panel.setMinimumHeight(620)
        action_panel.setMaximumHeight(810)
        action_panel.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding
        )
        action_layout = QVBoxLayout(action_panel)
        action_layout.setContentsMargins(38, 34, 38, 34)
        action_layout.setSpacing(0)
        action_layout.addWidget(self.status_label)
        action_layout.addSpacing(22)
        action_layout.addLayout(receive_actions)
        action_layout.addWidget(self.delivery_status)
        action_layout.addWidget(self.qr_panel)
        action_layout.addSpacing(48)
        action_layout.addWidget(print_panel)
        action_layout.addSpacing(11)
        action_layout.addStretch(1)
        action_layout.addLayout(buttons)

        body = QHBoxLayout()
        body.setSpacing(30)
        body.addLayout(preview_column, 35)
        body.addWidget(action_panel, 65, Qt.AlignmentFlag.AlignVCenter)

        layout.addWidget(title)
        layout.addLayout(body, 1)
        self._update_copy_controls()

    def reset(self) -> None:
        self._pixmap = QPixmap()
        self._result_path = None
        self.preview.setPixmap(QPixmap())
        self.preview.setText("결과 이미지")
        self.cut_guide_label.hide()
        self.status_label.setText("사진이 안전하게 저장되었습니다")
        self.print_status.clear()
        self.print_status.hide()
        self.delivery_status.clear()
        self.reset_qr()
        self.selected_print_copies = 1
        self.total_printed_copies = 0
        self._set_print_button_mode(False)
        self.set_actions_enabled(True)

    def set_result(
        self, path: Path, layout_name: str, layout_id: str | None = None
    ) -> None:
        pixmap = QPixmap(str(path))
        self._result_path = path
        self._pixmap = pixmap
        self.status_label.setText("사진이 안전하게 저장되었습니다")
        self.cut_guide_label.setVisible(layout_id == "vertical_strip")
        self.print_status.clear()
        self.print_status.hide()
        self.delivery_status.clear()
        self.reset_qr()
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
        self.print_status.show()

    def finish_print(self, mock: bool, copies: int) -> None:
        was_reprint = self.is_reprint
        self.total_printed_copies += copies
        action = "재인쇄" if was_reprint else "인쇄"
        self.print_status.setText(f"{copies}장 {action}가 완료되었습니다")
        self.print_status.show()
        self._set_print_button_mode(True)
        self.selected_print_copies = min(
            self.selected_print_copies, max(1, self.remaining_print_copies)
        )
        self.set_actions_enabled(True)

    def fail_print(self, message: str) -> None:
        self.print_status.setText(message)
        self.print_status.show()
        self.set_actions_enabled(True)

    def reset_qr(self) -> None:
        self._qr_requested = False
        self._qr_state = "unavailable"
        self._qr_png = b""
        self.qr_image.clear()
        self.qr_panel.hide()
        self.delivery_status.clear()

    def set_qr_uploading(self) -> None:
        self._qr_state = "uploading"

    def set_qr_ready(self, qr_png: bytes) -> None:
        self._qr_state = "ready"
        self._qr_png = qr_png
        if self._qr_requested:
            self._display_qr()

    def set_qr_unavailable(self) -> None:
        self._qr_state = "unavailable"
        self.qr_panel.hide()
        if self._qr_requested:
            self.delivery_status.setText(
                "QR 사진 다운로드를 현재 사용할 수 없습니다.\n사진은 정상적으로 저장되었습니다."
            )

    def request_qr(self) -> None:
        self._qr_requested = True
        if self._qr_state == "ready":
            self._display_qr()
        elif self._qr_state == "uploading":
            self.delivery_status.setText("사진 다운로드 QR을 준비하고 있습니다.")
        else:
            self.set_qr_unavailable()
        self.qr_requested.emit()

    def _display_qr(self) -> None:
        pixmap = QPixmap()
        if not pixmap.loadFromData(self._qr_png, "PNG"):
            self.set_qr_unavailable()
            return
        self.qr_image.setPixmap(
            pixmap.scaled(
                self.qr_image.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.delivery_status.clear()
        self.qr_panel.show()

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
