from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from ui.check_box import KioskCheckBox


class AdminPage(QWidget):
    save_requested = Signal(int, int, int, int, bool, bool)
    cancel_requested = Signal()
    export_contacts_requested = Signal()
    open_data_folder_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(48, 35, 48, 35)
        outer.setSpacing(18)

        title = QLabel("관리자 설정")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle = QLabel("행사 운영 중 필요한 값만 변경할 수 있습니다")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        panel = QWidget()
        panel.setObjectName("settingsPanel")
        form = QFormLayout(panel)
        form.setContentsMargins(28, 28, 28, 28)
        form.setHorizontalSpacing(22)
        form.setVerticalSpacing(20)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)

        self.first_countdown_spin = self._spin_box(3, 15, "초")
        self.countdown_spin = self._spin_box(3, 10, "초")
        self.capture_count_spin = self._spin_box(4, 8, "장")
        self.max_print_copies_spin = self._spin_box(1, 8, "장")
        self.hide_cursor_checkbox = KioskCheckBox("사용")
        self.hide_cursor_checkbox.setObjectName("operatorCheckBox")
        self.fullscreen_checkbox = KioskCheckBox("사용")
        self.fullscreen_checkbox.setObjectName("operatorCheckBox")

        form.addRow("첫 촬영 카운트다운", self.first_countdown_spin)
        form.addRow("이후 촬영 카운트다운", self.countdown_spin)
        form.addRow("실제 촬영 장수", self.capture_count_spin)
        form.addRow("최대 인쇄 가능 매수", self.max_print_copies_spin)
        form.addRow("마우스 포인터 숨기기", self.hide_cursor_checkbox)
        form.addRow("전체화면 모드", self.fullscreen_checkbox)
        self._setting_editors = (
            self.first_countdown_spin,
            self.countdown_spin,
            self.capture_count_spin,
            self.max_print_copies_spin,
            self.hide_cursor_checkbox,
            self.fullscreen_checkbox,
        )

        contact_panel = QWidget()
        contact_panel.setObjectName("contactStatsPanel")
        contact_layout = QVBoxLayout(contact_panel)
        contact_layout.setContentsMargins(30, 34, 30, 34)
        contact_layout.setSpacing(18)
        contact_title = QLabel("연락처 수집")
        contact_title.setObjectName("contactStatsHeading")
        self.contact_count_label = QLabel("수집된 연락처 0건")
        self.contact_count_label.setObjectName("contactStat")
        self.contact_session_count_label = QLabel("전달 신청 세션 0건")
        self.contact_session_count_label.setObjectName("contactStat")
        export_button = QPushButton("CSV로 내보내기")
        export_button.setObjectName("secondary")
        export_button.clicked.connect(self.export_contacts_requested)
        open_folder_button = QPushButton("데이터 폴더 열기")
        open_folder_button.setObjectName("secondary")
        open_folder_button.clicked.connect(self.open_data_folder_requested)
        contact_layout.addWidget(contact_title)
        contact_layout.addWidget(self.contact_count_label)
        contact_layout.addWidget(self.contact_session_count_label)
        contact_layout.addStretch(1)
        contact_layout.addWidget(export_button)
        contact_layout.addWidget(open_folder_button)

        content = QHBoxLayout()
        content.setSpacing(20)
        content.addWidget(panel, 3)
        content.addWidget(contact_panel, 2)

        note = QLabel("촬영 후 항상 최종 사진 4장과 배치 순서를 선택합니다.")
        note.setObjectName("settingsNote")
        note.setWordWrap(True)
        self.error_label = QLabel()
        self.error_label.setObjectName("error")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_label.hide()

        buttons = QHBoxLayout()
        cancel = QPushButton("취소")
        cancel.setObjectName("secondary")
        cancel.clicked.connect(self.cancel_requested)
        self.save_button = QPushButton("저장")
        self.save_button.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(self.save_button)

        outer.addWidget(title)
        outer.addWidget(subtitle)
        outer.addLayout(content, 1)
        outer.addWidget(note)
        outer.addWidget(self.error_label)
        outer.addLayout(buttons)

    @staticmethod
    def _spin_box(minimum: int, maximum: int, suffix: str) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(minimum, maximum)
        spin.setSuffix(f" {suffix}")
        spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return spin

    def set_values(
        self,
        first_countdown_seconds: int,
        countdown_seconds: int,
        capture_count: int,
        max_print_copies: int,
        hide_mouse_cursor: bool = False,
        fullscreen_mode: bool = False,
    ) -> None:
        self.first_countdown_spin.setValue(first_countdown_seconds)
        self.countdown_spin.setValue(countdown_seconds)
        self.capture_count_spin.setValue(capture_count)
        self.max_print_copies_spin.setValue(max_print_copies)
        self.hide_cursor_checkbox.setChecked(hide_mouse_cursor)
        self.fullscreen_checkbox.setChecked(fullscreen_mode)
        self.show_error("")

    def set_editing_enabled(self, enabled: bool) -> None:
        for editor in self._setting_editors:
            editor.setEnabled(enabled)
        self.save_button.setEnabled(enabled)
        if not enabled:
            self.show_error("작업 중에는 설정을 변경할 수 없습니다.")

    def set_contact_stats(self, contact_count: int, session_count: int) -> None:
        self.contact_count_label.setText(f"수집된 연락처 {contact_count}건")
        self.contact_session_count_label.setText(
            f"전달 신청 세션 {session_count}건"
        )

    def show_error(self, message: str) -> None:
        self.error_label.setText(message)
        self.error_label.setVisible(bool(message))

    def _save(self) -> None:
        self.save_requested.emit(
            self.first_countdown_spin.value(),
            self.countdown_spin.value(),
            self.capture_count_spin.value(),
            self.max_print_copies_spin.value(),
            self.hide_cursor_checkbox.isChecked(),
            self.fullscreen_checkbox.isChecked(),
        )
