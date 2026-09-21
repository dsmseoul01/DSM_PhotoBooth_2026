from __future__ import annotations

import logging
import os
import time
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QThread, Qt, Slot
from PySide6.QtGui import (
    QCloseEvent,
    QCursor,
    QKeyEvent,
    QKeySequence,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QInputDialog,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QWidget,
)

from camera.base import CameraController, CameraState
from camera.factory import create_camera
from core.config import AppConfig
from core.photo_uploader import HttpPhotoUploader
from core.operator_settings import OperatorSettings, OperatorSettingsStore
from core.session import PhotoSession, SessionManager
from photo.composer import PhotoComposer
from printer.base import PrinterController
from printer.mock_controller import MockPrinterController
from printer.windows_controller import WindowsPrinterController
from ui.admin_page import AdminPage
from ui.dialogs import ask_user_confirmation
from ui.frame_design_page import FrameDesignPage
from ui.frame_selection_page import FrameSelectionPage
from ui.photo_selection_page import PhotoSelectionPage
from ui.result_page import ResultPage
from ui.shooting_page import ShootingPage
from ui.styles import APP_STYLE
from ui.waiting_page import WaitingPage
from workers.capture_worker import CaptureWorker
from workers.camera_status_worker import CameraStatusWorker
from workers.compose_worker import ComposeWorker
from workers.frame_preview_worker import FramePreviewWorker, LargeFramePreviewWorker
from workers.live_view_worker import LiveViewWorker
from workers.photo_selection_preview_worker import PhotoSelectionPreviewWorker
from workers.print_worker import PrintWorker
from workers.upload_worker import UploadWorker


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.config = config
        self._logger = logging.getLogger("dsm_photo_booth")
        self._cursor_override_active = False
        self._admin_return_widget: QWidget | None = None

        for warning in config.frame_scan_warnings:
            self._logger.warning("프레임 탐색: %s", warning)
        self._thread: QThread | None = None
        self._worker: CaptureWorker | None = None
        self._camera_thread: QThread | None = None
        self._camera_worker: CameraStatusWorker | None = None
        self._live_view_thread: QThread | None = None
        self._live_view_worker: LiveViewWorker | None = None
        self._live_view_showing = False
        self._last_live_view_frame_at: float | None = None
        self._camera_error = ""
        self._camera_state = CameraState.DISCONNECTED
        self._print_thread: QThread | None = None
        self._print_worker: PrintWorker | None = None
        self._compose_thread: QThread | None = None
        self._compose_worker: ComposeWorker | None = None
        self._frame_preview_thread: QThread | None = None
        self._frame_preview_worker: FramePreviewWorker | None = None
        self._large_preview_thread: QThread | None = None
        self._large_preview_worker: LargeFramePreviewWorker | None = None
        self._selection_preview_thread: QThread | None = None
        self._selection_preview_worker: PhotoSelectionPreviewWorker | None = None
        self._active_selection_preview_request: (
            tuple[str, str, str, str, tuple[Path, ...]] | None
        ) = None
        self._queued_selection_preview_request: (
            tuple[str, str, str, str, tuple[Path, ...]] | None
        ) = None
        self._latest_selection_preview_request_id: str | None = None
        self._pending_selection_preview_result: tuple[str, str, bytes] | None = None
        self._active_large_preview_request: tuple[str, str, str] | None = None
        self._queued_large_preview_request: tuple[str, str, str] | None = None
        self._pending_large_preview_result: tuple[str, str, str, bytes] | None = None
        self._frame_thumbnail_cache: dict[str, dict[str, bytes]] = {}
        self._upload_jobs: dict[str, tuple[QThread, UploadWorker]] = {}
        self._pending_result_path: Path | None = None
        self._pending_selection_paths: list[Path] = []
        self._pending_capture_error = ""
        self._pending_compose_result: Path | None = None
        self._pending_compose_error = ""
        self._pending_frame_previews: dict[str, bytes] = {}
        self._pending_frame_preview_error = ""
        self._selected_photo_paths: list[Path] = []
        self._pending_print_success = False
        self._pending_print_error = ""
        self._current_result_path: Path | None = None
        self._current_session: PhotoSession | None = None
        self._current_print_copies = 1
        self._return_home_after_capture = False
        self._selected_layout_id = config.default_layout_id
        self._selected_frame_id = ""
        self._session_manager = SessionManager(config.session_directory)
        self._settings_store = OperatorSettingsStore(config.operator_settings_path)
        self._camera = self._make_camera()
        self._printer = self._make_printer()
        self._composer = PhotoComposer(
            (config.output_width, config.output_height),
            config.output_dpi,
            config.jpeg_quality,
            config.layouts,
            config.frame_path,
            mirror_photos=config.live_view_mirror,
        )

        self.setWindowTitle("DSM PHOTO BOOTH")
        self.resize(1100, 800)
        self.setMinimumSize(800, 600)
        self.setStyleSheet(APP_STYLE)

        self.stack = QStackedWidget()
        self.waiting_page = WaitingPage()
        self.admin_page = AdminPage()
        self.frame_selection_page = FrameSelectionPage()
        self.frame_design_page = FrameDesignPage()
        self.shooting_page = ShootingPage(live_view_mirror=config.live_view_mirror)
        self.photo_selection_page = PhotoSelectionPage(
            mirror_photos=config.live_view_mirror
        )
        self.result_page = ResultPage()
        self.result_page.set_max_print_copies(config.max_print_copies)
        self.stack.addWidget(self.waiting_page)
        self.stack.addWidget(self.admin_page)
        self.stack.addWidget(self.frame_selection_page)
        self.stack.addWidget(self.frame_design_page)
        self.stack.addWidget(self.shooting_page)
        self.stack.addWidget(self.photo_selection_page)
        self.stack.addWidget(self.result_page)
        self.setCentralWidget(self.stack)
        self._admin_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._admin_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._admin_shortcut.activated.connect(self._request_admin_pin)
        self._admin_escape_shortcut = QShortcut(QKeySequence("Esc"), self)
        self._admin_escape_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._admin_escape_shortcut.activated.connect(self._close_admin)
        self._admin_escape_shortcut.setEnabled(False)
        self._cursor_toggle_shortcut = QShortcut(QKeySequence("Ctrl+Shift+M"), self)
        self._cursor_toggle_shortcut.activated.connect(self._toggle_mouse_cursor)
        self._fullscreen_shortcut = QShortcut(QKeySequence("F11"), self)
        self._fullscreen_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._fullscreen_shortcut.activated.connect(self._toggle_fullscreen)
        self._close_shortcut = QShortcut(QKeySequence("Alt+F4"), self)
        self._close_shortcut.setContext(Qt.ShortcutContext.WindowShortcut)
        self._close_shortcut.activated.connect(self.close)

        self.waiting_page.start_requested.connect(self.show_frame_selection)
        self.waiting_page.admin_requested.connect(self._request_admin_pin)
        self.waiting_page.camera_refresh_requested.connect(self._connect_camera)
        self.waiting_page.camera_refresh_button.setVisible(not config.mock_camera)
        self.admin_page.cancel_requested.connect(self._close_admin)
        self.admin_page.save_requested.connect(self._save_operator_settings)
        self.frame_selection_page.back_requested.connect(self.show_waiting)
        self.frame_selection_page.capture_requested.connect(
            self.start_capture
        )
        self.frame_design_page.back_requested.connect(
            self.show_photo_selection
        )
        self.frame_design_page.capture_requested.connect(
            self.start_final_composition
        )
        self.frame_design_page.large_preview_requested.connect(
            self._update_filtered_frame_preview
        )
        self.shooting_page.home_requested.connect(self._request_capture_home)
        self.shooting_page.retry_requested.connect(self._retry_capture)
        self.photo_selection_page.selection_confirmed.connect(
            self.prepare_frame_design_previews
        )
        self.photo_selection_page.selection_changed.connect(
            self._update_selection_preview
        )
        self.result_page.retake_requested.connect(self.return_home_after_result)
        self.result_page.print_requested.connect(self.start_print)
        self._connect_camera()
        self._connect_printer()
        self.show_waiting()

        self._apply_cursor_visibility()

    def _make_camera(self) -> CameraController:
        return create_camera(self.config)

    def _make_printer(self) -> PrinterController:
        if self.config.printer_mode == "real":
            return WindowsPrinterController(self.config.printer_name)
        return MockPrinterController(self.config.mock_print_delay_ms)

    def _render_camera_state(self) -> None:
        self.waiting_page.set_camera_state(
            self._camera_state, self.config.mock_camera
        )
        self.waiting_page.show_error(
            self._camera_error if self._camera_state is CameraState.ERROR else ""
        )
        show_retry = (
            not self.config.mock_camera
            and self._camera_state in {CameraState.ERROR, CameraState.DISCONNECTED}
        )
        self.waiting_page.camera_refresh_button.setVisible(show_retry)
        self.waiting_page.camera_refresh_button.setEnabled(
            show_retry and self._camera_thread is None
        )

    def _set_camera_state(
        self, state: CameraState, error_message: str = ""
    ) -> None:
        previous = self._camera_state
        self._camera_state = state
        self._camera_error = error_message if state is CameraState.ERROR else ""
        self._logger.info(
            "카메라 상태 전환: %s -> %s",
            previous.value,
            state.value,
        )
        self._render_camera_state()

    def _connect_camera(self) -> None:
        if self._is_busy():
            return
        if not self.config.mock_camera:
            self._set_camera_state(CameraState.INITIALIZING)
            thread = QThread(self)
            worker = CameraStatusWorker(self._camera)
            worker.moveToThread(thread)
            thread.started.connect(worker.run)
            worker.failed.connect(self._on_camera_status_failed)
            worker.finished.connect(thread.quit)
            worker.finished.connect(worker.deleteLater)
            thread.finished.connect(self._on_camera_status_finished)
            thread.finished.connect(thread.deleteLater)
            self._camera_thread, self._camera_worker = thread, worker
            thread.start()
            return
        try:
            self._camera.preflight()
            self._set_camera_state(
                CameraState.READY
                if self._camera.is_ready()
                else CameraState.DISCONNECTED
            )
        except Exception as exc:
            self._logger.exception("카메라 연결 실패")
            self._set_camera_state(CameraState.ERROR, str(exc))

    @Slot(str)
    def _on_camera_status_failed(self, message: str) -> None:
        self._set_camera_state(CameraState.ERROR, message)

    @Slot()
    def _on_camera_status_finished(self) -> None:
        self._camera_thread = None
        self._camera_worker = None
        if self._camera_state is CameraState.INITIALIZING:
            if self._camera.is_ready():
                self._set_camera_state(CameraState.READY)
            else:
                self._set_camera_state(
                    CameraState.ERROR,
                    "카메라를 준비하지 못했습니다. 카메라 다시 확인을 눌러 주세요.",
                )
        else:
            self._render_camera_state()

    def _connect_printer(self) -> None:
        try:
            self._printer.connect()
            self.waiting_page.set_printer_status(
                self._printer.is_available(), self.config.printer_mode == "mock"
            )
        except Exception as exc:
            self._logger.exception("프린터 연결 실패")
            self.waiting_page.set_printer_status(False)
            self.waiting_page.show_error(str(exc))

    @Slot()
    def show_waiting(self) -> None:
        if self._is_busy():
            return
        self._stop_live_view()
        self._render_camera_state()
        self.waiting_page.set_printer_status(
            self._printer.is_available(), self.config.printer_mode == "mock"
        )
        self._show_user_page(self.waiting_page)

    @Slot()
    def show_frame_selection(self) -> None:
        if self._is_busy():
            return
        self.frame_selection_page.reset_selection()
        self.stack.setCurrentWidget(self.frame_selection_page)

    @Slot()
    def show_selected_layout_selection(self) -> None:
        if self._is_busy():
            return
        self.frame_selection_page.reset_selection(self._selected_layout_id)
        self.stack.setCurrentWidget(self.frame_selection_page)

    @Slot()
    def show_photo_selection(self) -> None:
        if self._is_busy() or self.photo_selection_page.model is None:
            return
        self.photo_selection_page.set_busy(False)
        self.stack.setCurrentWidget(self.photo_selection_page)

    def _is_busy(self) -> bool:
        return any(
            thread is not None
            for thread in (
                self._thread,
                self._frame_preview_thread,
                self._compose_thread,
                self._print_thread,
                self._camera_thread,
            )
        )

    @Slot()
    def _request_admin_pin(self) -> None:
        if self.stack.currentWidget() is self.admin_page:
            return
        self._admin_return_widget = self.stack.currentWidget()
        self._apply_cursor_visibility(force_visible=True)
        pin, accepted = QInputDialog.getText(
            self,
            "관리자 모드",
            "관리자 PIN을 입력해 주세요.",
            QLineEdit.EchoMode.Password,
        )
        if accepted and self.open_admin_with_pin(pin):
            return
        self._admin_return_widget = None
        self._apply_cursor_visibility()

    def open_admin_with_pin(self, pin: str) -> bool:
        if pin != self.config.admin_pin:
            self.waiting_page.show_error("관리자 PIN이 올바르지 않습니다.")
            return False
        if self._admin_return_widget is None:
            current = self.stack.currentWidget()
            self._admin_return_widget = (
                current if current is not self.admin_page else self.waiting_page
            )
        self._apply_cursor_visibility(force_visible=True)
        self.admin_page.set_values(
            self.config.first_countdown_seconds,
            self.config.countdown_seconds,
            self.config.capture_count,
            self.config.max_print_copies,
            self.config.hide_mouse_cursor,
            self.config.kiosk_fullscreen,
        )
        self.admin_page.set_editing_enabled(not self._is_busy())
        self.stack.setCurrentWidget(self.admin_page)
        self._admin_escape_shortcut.setEnabled(True)
        return True

    @Slot()
    def _close_admin(self) -> None:
        if self.stack.currentWidget() is not self.admin_page:
            return
        target = self._admin_return_widget or self.waiting_page
        if target is self.admin_page:
            target = self.waiting_page
        self.stack.setCurrentWidget(target)
        self._admin_return_widget = None
        self._admin_escape_shortcut.setEnabled(False)
        self._apply_cursor_visibility()
        if target is self.shooting_page and self._worker is not None:
            self._worker.acknowledge_shooting_screen()

    def _show_user_page(self, page: QWidget) -> None:
        if self.stack.currentWidget() is self.admin_page:
            self._admin_return_widget = page
            return
        self.stack.setCurrentWidget(page)

    def _apply_cursor_visibility(self, *, force_visible: bool = False) -> None:
        should_hide = self.config.hide_mouse_cursor and not force_visible
        if should_hide and not self._cursor_override_active:
            QApplication.setOverrideCursor(QCursor(Qt.CursorShape.BlankCursor))
            self._cursor_override_active = True
        elif not should_hide and self._cursor_override_active:
            QApplication.restoreOverrideCursor()
            self._cursor_override_active = False

    @Slot()
    def _toggle_mouse_cursor(self) -> None:
        hide_mouse_cursor = not self.config.hide_mouse_cursor
        settings = OperatorSettings(
            countdown_seconds=self.config.countdown_seconds,
            capture_count=self.config.capture_count,
            max_print_copies=self.config.max_print_copies,
            first_countdown_seconds=self.config.first_countdown_seconds,
            hide_mouse_cursor=hide_mouse_cursor,
            fullscreen_mode=self.config.kiosk_fullscreen,
        )
        try:
            self._settings_store.save(settings)
        except Exception:
            self._logger.exception("마우스 포인터 설정 저장 실패")
            return
        self.config = replace(
            self.config,
            hide_mouse_cursor=hide_mouse_cursor,
        )
        self.admin_page.hide_cursor_checkbox.setChecked(hide_mouse_cursor)
        self._logger.info(
            "마우스 포인터 숨김 설정 변경: enabled=%s", hide_mouse_cursor
        )
        self._apply_cursor_visibility(
            force_visible=self.stack.currentWidget() is self.admin_page
        )

    def _apply_fullscreen_mode(self, enabled: bool) -> None:
        if enabled:
            self.showFullScreen()
        else:
            self.showNormal()

    @Slot()
    def _toggle_fullscreen(self) -> None:
        fullscreen_mode = not self.isFullScreen()
        settings = OperatorSettings(
            countdown_seconds=self.config.countdown_seconds,
            capture_count=self.config.capture_count,
            max_print_copies=self.config.max_print_copies,
            first_countdown_seconds=self.config.first_countdown_seconds,
            hide_mouse_cursor=self.config.hide_mouse_cursor,
            fullscreen_mode=fullscreen_mode,
        )
        try:
            self._settings_store.save(settings)
        except Exception:
            self._logger.exception("전체화면 설정 저장 실패")
            return
        self.config = replace(self.config, kiosk_fullscreen=fullscreen_mode)
        self.admin_page.fullscreen_checkbox.setChecked(fullscreen_mode)
        self._logger.info("전체화면 설정 변경: enabled=%s", fullscreen_mode)
        self._apply_fullscreen_mode(fullscreen_mode)

    @Slot(int, int, int, int, bool, bool)
    def _save_operator_settings(
        self,
        first_countdown_seconds: int,
        countdown_seconds: int,
        capture_count: int,
        max_print_copies: int,
        hide_mouse_cursor: bool,
        fullscreen_mode: bool,
    ) -> None:
        if self._is_busy():
            self.admin_page.show_error("작업 중에는 설정을 변경할 수 없습니다.")
            return
        try:
            settings = OperatorSettings(
                countdown_seconds=countdown_seconds,
                capture_count=capture_count,
                max_print_copies=max_print_copies,
                first_countdown_seconds=first_countdown_seconds,
                hide_mouse_cursor=hide_mouse_cursor,
                fullscreen_mode=fullscreen_mode,
            )
            self._settings_store.save(settings)
            self.config = replace(
                self.config,
                first_countdown_seconds=int(settings.first_countdown_seconds),
                countdown_seconds=settings.countdown_seconds,
                capture_count=settings.capture_count,
                max_print_copies=settings.max_print_copies,
                hide_mouse_cursor=settings.hide_mouse_cursor,
                kiosk_fullscreen=settings.fullscreen_mode,
            )
            self.result_page.set_max_print_copies(settings.max_print_copies)
            self._logger.info(
                "관리자 설정 적용: first_countdown=%s, countdown=%s, "
                "capture_count=%s, max_print=%s, hide_cursor=%s, fullscreen=%s",
                settings.first_countdown_seconds,
                settings.countdown_seconds,
                settings.capture_count,
                settings.max_print_copies,
                settings.hide_mouse_cursor,
                settings.fullscreen_mode,
            )
            self._apply_fullscreen_mode(settings.fullscreen_mode)
            self._close_admin()
        except Exception:
            self._logger.exception("관리자 설정 저장 실패")
            self.admin_page.show_error("설정을 저장하지 못했습니다. 다시 시도해 주세요.")

    @Slot(str)
    def start_capture(self, layout_id: str | None = None) -> None:
        if self._is_busy():
            return
        selected_layout_id = layout_id or self.frame_selection_page.selected_layout_id
        if selected_layout_id is None:
            return
        try:
            self.config.layout_for(selected_layout_id)
        except ValueError:
            self._logger.exception("지원하지 않는 레이아웃 선택: %s", selected_layout_id)
            return
        self._selected_layout_id = selected_layout_id
        _, _, slot_width, slot_height = self.config.layout_for(selected_layout_id)[
            "photo_slots"
        ][0]
        self.shooting_page.preview.set_crop_aspect(slot_width, slot_height)
        self._selected_frame_id = ""
        self._selected_photo_paths = []
        self.frame_design_page.reset()
        self.photo_selection_page.reset()
        self._return_home_after_capture = False
        self._pending_result_path = None
        self._pending_selection_paths = []
        self._pending_capture_error = ""
        try:
            session = self._session_manager.create()
        except Exception:
            self._logger.exception("세션 생성 실패")
            self.waiting_page.show_error(
                "사진 저장 폴더를 만들 수 없습니다. 저장 공간과 권한을 확인해 주세요."
            )
            return
        self._current_session = session
        self._latest_selection_preview_request_id = None
        self._queued_selection_preview_request = None
        self._pending_selection_preview_result = None
        self._composer.begin_preview_session(session.session_id)

        self._launch_capture_worker(session)

    def _launch_capture_worker(self, session: PhotoSession, *, resume: bool = False) -> None:
        self._pending_capture_error = ""
        self._pending_selection_paths = []
        self._return_home_after_capture = False

        wait_for_screen = not self.config.mock_camera and not resume
        if wait_for_screen:
            self.frame_selection_page.set_preparing(True)
        else:
            self._show_shooting_screen()

        thread = QThread(self)
        worker = CaptureWorker(
            self.config,
            self._camera,
            self._composer,
            session,
            self._selected_layout_id,
            resume=resume,
            wait_for_shooting_screen=wait_for_screen,
            initial_live_view_af=(
                wait_for_screen
                and self.config.camera_autofocus
                and self.config.live_view_enabled
            ),
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.prepared.connect(self._on_capture_prepared)
        worker.countdown_changed.connect(self.shooting_page.update_countdown)
        worker.countdown_changed.connect(self._log_live_view_capture_cue)
        worker.photo_saved.connect(self._on_photo_saved)
        worker.completed.connect(self._on_capture_completed)
        worker.selection_required.connect(self._on_selection_required)
        worker.failed.connect(self._on_capture_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._thread = thread
        self._worker = worker
        thread.start()

    def _show_shooting_screen(self, *, initial_live_view_af: bool = False) -> None:
        self._start_live_view()
        if initial_live_view_af:
            self.shooting_page.show_initial_focus(self.config.capture_count)
        else:
            self.shooting_page.update_countdown(
                self.config.first_countdown_seconds, 1, self.config.capture_count
            )
        self.shooting_page.set_home_enabled(True)
        self._show_user_page(self.shooting_page)

    @Slot()
    def _on_capture_prepared(self) -> None:
        if self._worker is None:
            return
        self.frame_selection_page.set_preparing(False)
        self._show_shooting_screen(initial_live_view_af=self._worker.initial_live_view_af)
        if self.stack.currentWidget() is self.shooting_page:
            self._worker.acknowledge_shooting_screen()

    @Slot()
    def _retry_capture(self) -> None:
        if self._is_busy() or self._current_session is None:
            return
        if not self.config.mock_camera and not ask_user_confirmation(
            self, window_title="촬영 다시 시도", heading="카메라를 확인하셨나요?",
            body=("시간 초과/전송 오류가 있었다면 digiCamControl을 재시작해 주세요. "
                  "이미 저장된 원본은 유지하고, 저장되지 않은 컷부터 다시 촬영합니다."),
            accept_text="다시 시도",
        ):
            return
        self._launch_capture_worker(self._current_session, resume=True)

    @Slot(int, str)
    def _on_photo_saved(self, number: int, path: str) -> None:
        self._logger.info("%s번째 사진 저장 확인: %s", number, path)
        if not self.config.mock_camera and self.config.live_view_enabled:
            self._logger.info(
                "LiveView after capture: cut=%s, worker_running=%s, frame_age=%s",
                number, self._live_view_showing, self._live_view_frame_age(),
            )
        self.shooting_page.show_processing()

    @Slot(int, int, int)
    def _log_live_view_capture_cue(self, remaining: int, number: int, _total: int) -> None:
        if remaining == 0 and not self.config.mock_camera and self.config.live_view_enabled:
            self._logger.info(
                "LiveView capture cue: cut=%s, worker_running=%s, frame_age=%s",
                number, self._live_view_showing, self._live_view_frame_age(),
            )

    def _live_view_frame_age(self) -> str:
        if self._last_live_view_frame_at is None:
            return "no frame yet"
        return f"{time.monotonic() - self._last_live_view_frame_at:.2f}s"

    @Slot(str)
    def _on_capture_completed(self, result_path: str) -> None:
        self._pending_result_path = Path(result_path)
        self._logger.info("결과 화면 준비: %s", result_path)

    @Slot(object)
    def _on_selection_required(self, paths: object) -> None:
        if self._camera.is_ready():
            self._set_camera_state(CameraState.READY)
        self._pending_selection_paths = [Path(path) for path in paths]
        self._logger.info(
            "사진 선택 대기: captured=%s", len(self._pending_selection_paths)
        )

    @Slot(str)
    def _on_capture_failed(self, message: str) -> None:
        self._pending_capture_error = message
        if not self.config.mock_camera and not self._return_home_after_capture:
            self._set_camera_state(CameraState.ERROR, message)

    @Slot()
    def _on_thread_finished(self) -> None:
        self._thread = None
        self._worker = None
        self.frame_selection_page.set_preparing(False)
        self._stop_live_view()
        if self._return_home_after_capture:
            self._return_home_after_capture = False
            if self._current_session is not None:
                self._composer.end_preview_session(
                    self._current_session.session_id
                )
            self._latest_selection_preview_request_id = None
            self._queued_selection_preview_request = None
            self._pending_selection_preview_result = None
            self._pending_result_path = None
            self._pending_selection_paths = []
            self._pending_capture_error = ""
            if not self.config.mock_camera and not self._camera.is_ready():
                self._set_camera_state(CameraState.DISCONNECTED)
            self.show_waiting()
            return
        if self._pending_result_path is not None:
            self._show_result(self._pending_result_path)
            self._pending_result_path = None
        elif self._pending_selection_paths:
            layout = self.config.layout_for(self._selected_layout_id)
            self.photo_selection_page.set_preview_layout(
                list(layout.get("photo_slots", [])),
                list(layout.get("copy_offsets", [[0, 0]])),
                (self.config.output_width, self.config.output_height),
                self._selected_layout_id,
            )
            self.photo_selection_page.set_photos(
                self._pending_selection_paths, self.config.photo_count
            )
            self._show_user_page(self.photo_selection_page)
            self._pending_selection_paths = []
        elif self._pending_capture_error:
            self.shooting_page.show_capture_error(self._pending_capture_error)
            self._show_user_page(self.shooting_page)
            self._pending_capture_error = ""

    @Slot(object)
    def _update_selection_preview(self, selected_paths: object) -> None:
        try:
            frames = self.config.frames_for(self._selected_layout_id)
            if not frames:
                raise ValueError("선택할 프레임 디자인이 없습니다.")
            session_id = (
                self._current_session.session_id
                if self._current_session is not None
                else "__preview__"
            )
            signature = (
                session_id,
                self._selected_layout_id,
                str(frames[0]["id"]),
                tuple(Path(path) for path in selected_paths),
            )
            active = self._active_selection_preview_request
            if active is not None and active[1:] == signature:
                self._latest_selection_preview_request_id = active[0]
                self._queued_selection_preview_request = None
                return
            queued = self._queued_selection_preview_request
            if queued is not None and queued[1:] == signature:
                self._latest_selection_preview_request_id = queued[0]
                return
            request = (uuid4().hex, *signature)
            self._latest_selection_preview_request_id = request[0]
            if self._selection_preview_thread is not None:
                self._queued_selection_preview_request = request
                return
            self._start_selection_preview(request)
        except Exception:
            self._logger.exception("사진 선택 미리보기 생성 실패")

    def _start_selection_preview(
        self, request: tuple[str, str, str, str, tuple[Path, ...]]
    ) -> None:
        request_id, session_id, layout_id, frame_id, paths = request
        self._active_selection_preview_request = request
        self._pending_selection_preview_result = None
        thread = QThread(self)
        worker = PhotoSelectionPreviewWorker(
            self._composer,
            request_id,
            session_id,
            list(paths),
            layout_id,
            frame_id,
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(self._on_selection_preview_completed)
        worker.failed.connect(self._on_selection_preview_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_selection_preview_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._selection_preview_thread = thread
        self._selection_preview_worker = worker
        thread.start()

    @Slot(str, str, bytes)
    def _on_selection_preview_completed(
        self, request_id: str, session_id: str, data: bytes
    ) -> None:
        self._pending_selection_preview_result = (request_id, session_id, data)

    @Slot(str, str, str)
    def _on_selection_preview_failed(
        self, request_id: str, session_id: str, message: str
    ) -> None:
        if request_id == self._latest_selection_preview_request_id:
            self._logger.error(
                "사진 선택 미리보기 생성 실패: session=%s, reason=%s",
                session_id,
                message,
            )

    @Slot()
    def _on_selection_preview_thread_finished(self) -> None:
        self._selection_preview_thread = None
        self._selection_preview_worker = None
        self._active_selection_preview_request = None
        result = self._pending_selection_preview_result
        self._pending_selection_preview_result = None
        if result is not None:
            request_id, session_id, data = result
            session_is_current = (
                self._current_session is not None
                and self._current_session.session_id == session_id
            ) or (self._current_session is None and session_id == "__preview__")
            if (
                request_id == self._latest_selection_preview_request_id
                and session_is_current
            ):
                pixmap = QPixmap()
                if pixmap.loadFromData(data, "PNG"):
                    self.photo_selection_page.set_preview(pixmap)
        queued = self._queued_selection_preview_request
        self._queued_selection_preview_request = None
        if (
            queued is not None
            and queued[0] == self._latest_selection_preview_request_id
        ):
            self._start_selection_preview(queued)

    @Slot(object)
    def prepare_frame_design_previews(self, selected_paths: object) -> None:
        if self._is_busy() or self._current_session is None:
            return
        paths = [Path(path) for path in selected_paths]
        if len(paths) != self.config.photo_count:
            return
        try:
            frames = self.config.frames_for(self._selected_layout_id)
            if not frames:
                raise ValueError("선택할 프레임 디자인이 없습니다.")
        except Exception:
            self._logger.exception("프레임 디자인 정보 준비 실패")
            self.photo_selection_page.set_busy(False)
            return
        self._selected_photo_paths = paths
        self.photo_selection_page.set_busy(True, "프레임 디자인을 준비하고 있습니다…")
        self._pending_frame_previews = {}
        self._pending_frame_preview_error = ""

        cached = self._frame_thumbnail_cache.get(self._selected_layout_id, {})
        frame_ids = {str(frame["id"]) for frame in frames}
        if frame_ids and set(cached) == frame_ids:
            self._pending_frame_previews = dict(cached)
            self._show_frame_design_previews()
            return

        thread = QThread(self)
        worker = FramePreviewWorker(
            self._composer,
            self._selected_layout_id,
            frames,
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(self._on_frame_previews_completed)
        worker.failed.connect(self._on_frame_previews_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_frame_preview_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._frame_preview_thread = thread
        self._frame_preview_worker = worker
        thread.start()

    @Slot(object)
    def _on_frame_previews_completed(self, previews: object) -> None:
        self._pending_frame_previews = dict(previews)

    @Slot(str)
    def _on_frame_previews_failed(self, message: str) -> None:
        self._pending_frame_preview_error = message

    @Slot()
    def _on_frame_preview_thread_finished(self) -> None:
        self._frame_preview_thread = None
        self._frame_preview_worker = None
        self._show_frame_design_previews()

    def _show_frame_design_previews(self) -> None:
        if not self._pending_frame_previews:
            self._logger.error(
                "프레임 디자인 미리보기 실패: %s", self._pending_frame_preview_error
            )
            self.photo_selection_page.set_busy(False)
            return
        self._frame_thumbnail_cache[self._selected_layout_id] = dict(
            self._pending_frame_previews
        )
        pixmaps: dict[str, QPixmap] = {}
        for frame_id, data in self._pending_frame_previews.items():
            thumbnail = QPixmap()
            thumbnail.loadFromData(data, "PNG")
            pixmaps[frame_id] = thumbnail.scaled(
                300, 450,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        frames = self.config.frames_for(self._selected_layout_id)
        self.frame_design_page.set_frames(
            str(
                self.config.layout_for(self._selected_layout_id).get(
                    "display_name", self._selected_layout_id
                )
            ),
            frames,
            pixmaps,
            str(frames[0]["id"]),
            None,
            self._selected_layout_id,
        )
        self._pending_frame_previews = {}
        self._pending_frame_preview_error = ""
        self._show_user_page(self.frame_design_page)

    @Slot(str, str)
    def _update_filtered_frame_preview(self, frame_id: str, filter_id: str) -> None:
        """Queue one selected large preview without blocking the GUI thread."""
        session = self._current_session
        if session is None or not self._selected_photo_paths:
            return
        request = (session.session_id, frame_id, filter_id)
        if self._large_preview_thread is not None:
            self._queued_large_preview_request = (
                None if request == self._active_large_preview_request else request
            )
            return
        self._start_large_frame_preview(request)

    def _start_large_frame_preview(self, request: tuple[str, str, str]) -> None:
        session_id, frame_id, filter_id = request
        if (
            self._current_session is None
            or self._current_session.session_id != session_id
            or not self._selected_photo_paths
        ):
            return
        self._active_large_preview_request = request
        self._pending_large_preview_result = None
        thread = QThread(self)
        worker = LargeFramePreviewWorker(
            self._composer,
            session_id,
            self._selected_photo_paths,
            self._selected_layout_id,
            frame_id,
            filter_id,
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(self._on_large_preview_completed)
        worker.failed.connect(self._on_large_preview_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_large_preview_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._large_preview_thread = thread
        self._large_preview_worker = worker
        thread.start()

    @Slot(str, str, str, bytes)
    def _on_large_preview_completed(
        self,
        session_id: str,
        frame_id: str,
        filter_id: str,
        data: bytes,
    ) -> None:
        self._pending_large_preview_result = (
            session_id, frame_id, filter_id, data
        )

    @Slot(str, str, str, str)
    def _on_large_preview_failed(
        self,
        session_id: str,
        frame_id: str,
        filter_id: str,
        message: str,
    ) -> None:
        self._logger.error(
            "큰 프레임 미리보기 생성 실패: session=%s, frame=%s, filter=%s, reason=%s",
            session_id,
            frame_id,
            filter_id,
            message,
        )
        if (
            self._current_session is not None
            and self._current_session.session_id == session_id
        ):
            self.frame_design_page.set_large_preview_failed(frame_id, filter_id)

    @Slot()
    def _on_large_preview_thread_finished(self) -> None:
        self._large_preview_thread = None
        self._large_preview_worker = None
        self._active_large_preview_request = None
        result = self._pending_large_preview_result
        self._pending_large_preview_result = None
        if result is not None:
            session_id, frame_id, filter_id, data = result
            if (
                self._current_session is not None
                and self._current_session.session_id == session_id
            ):
                full_preview = QPixmap()
                full_preview.loadFromData(data, "PNG")
                self.frame_design_page.set_filtered_large_preview(
                    frame_id,
                    filter_id,
                    full_preview.scaled(
                        420,
                        630,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    ),
                )
        queued = self._queued_large_preview_request
        self._queued_large_preview_request = None
        if queued is not None:
            self._start_large_frame_preview(queued)

    @Slot(str)
    def start_final_composition(self, frame_id: str) -> None:
        if self._is_busy() or self._current_session is None:
            return
        paths = list(self._selected_photo_paths)
        if len(paths) != self.config.photo_count:
            return
        try:
            self.config.frame_for(self._selected_layout_id, frame_id)
        except ValueError:
            return
        self._selected_frame_id = frame_id
        self.frame_design_page.capture_button.setEnabled(False)
        self._pending_compose_result = None
        self._pending_compose_error = ""

        thread = QThread(self)
        worker = ComposeWorker(
            self._composer,
            paths,
            self._current_session.result_path,
            self._selected_layout_id,
            frame_id,
            self.frame_design_page.selected_filter_id,
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(self._on_compose_completed)
        worker.failed.connect(self._on_compose_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_compose_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._compose_thread = thread
        self._compose_worker = worker
        thread.start()

    @Slot(str)
    def _on_compose_completed(self, result_path: str) -> None:
        self._pending_compose_result = Path(result_path)

    @Slot(str)
    def _on_compose_failed(self, message: str) -> None:
        self._pending_compose_error = message

    @Slot()
    def _on_compose_thread_finished(self) -> None:
        self._compose_thread = None
        self._compose_worker = None
        if self._pending_compose_result is not None:
            self._show_result(self._pending_compose_result)
            self._pending_compose_result = None
        else:
            self.waiting_page.show_error(
                self._pending_compose_error or "사진 합성을 완료하지 못했습니다."
            )
            self.frame_design_page.capture_button.setEnabled(True)
            self._show_user_page(self.waiting_page)
        self._pending_compose_error = ""

    def _show_result(self, result_path: Path) -> None:
        self._current_result_path = result_path
        layout_name = self._composer.layout_display_name(self._selected_layout_id)
        self.result_page.set_max_print_copies(self.config.max_print_copies)
        self.result_page.set_result(
            self._current_result_path,
            layout_name,
            self._selected_layout_id,
        )
        self._show_user_page(self.result_page)
        self._start_qr_upload()

    def _start_qr_upload(self) -> None:
        session = self._current_session
        result_path = self._current_result_path
        if session is None or result_path is None:
            return
        key = os.environ.get("PHOTOBOOTH_DEVICE_KEY", "")
        if not self.config.qr_upload_enabled or not key:
            self._logger.info("QR 업로드 비활성화: 설정 또는 기기 인증키 없음")
            self.result_page.set_qr_unavailable()
            return
        try:
            uploader = HttpPhotoUploader(self.config.qr_upload_endpoint, key)
        except ValueError:
            self._logger.warning("QR 업로드 비활성화: HTTPS endpoint 설정 오류")
            self.result_page.set_qr_unavailable()
            return
        self.result_page.set_qr_uploading()
        thread = QThread(self)
        worker = UploadWorker(session.session_id, result_path, uploader)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(self._on_upload_completed)
        worker.failed.connect(self._on_upload_failed)
        worker.finished.connect(thread.quit, Qt.ConnectionType.DirectConnection)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(
            lambda sid=session.session_id: self._on_upload_thread_finished(sid)
        )
        thread.finished.connect(thread.deleteLater)
        self._upload_jobs[session.session_id] = (thread, worker)
        self._logger.info("QR 업로드 시작: session=%s", session.session_id)
        thread.start()

    @Slot(str, object, bytes)
    def _on_upload_completed(self, session_id: str, _info: object, qr_png: bytes) -> None:
        self._logger.info("QR 업로드 완료: session=%s", session_id)
        if (
            self._current_session is not None
            and self._current_session.session_id == session_id
            and self._current_result_path is not None
        ):
            self.result_page.set_qr_ready(qr_png)

    @Slot(str, str)
    def _on_upload_failed(self, session_id: str, reason: str) -> None:
        self._logger.warning("QR 업로드 실패: session=%s, reason=%s", session_id, reason)
        if (
            self._current_session is not None
            and self._current_session.session_id == session_id
            and self._current_result_path is not None
        ):
            self.result_page.set_qr_unavailable()

    def _on_upload_thread_finished(self, session_id: str) -> None:
        self._upload_jobs.pop(session_id, None)

    @Slot()
    def return_home_after_result(self) -> None:
        if self._is_busy():
            return
        self._logger.info(
            "결과 화면에서 처음으로 복귀: session=%s, result=%s",
            self._current_session.directory if self._current_session else "",
            self._current_result_path or "",
        )
        if self._current_session is not None:
            self._composer.end_preview_session(self._current_session.session_id)
        self._latest_selection_preview_request_id = None
        self._queued_selection_preview_request = None
        self._pending_selection_preview_result = None
        self._current_result_path = None
        self._current_session = None
        self._selected_photo_paths = []
        self._selected_frame_id = ""
        self._current_print_copies = 1
        self._pending_result_path = None
        self._pending_selection_paths = []
        self._pending_capture_error = ""
        self._pending_compose_result = None
        self._pending_compose_error = ""
        self._pending_frame_previews = {}
        self._pending_frame_preview_error = ""
        self.frame_selection_page.reset_selection()
        self.frame_design_page.reset()
        self.photo_selection_page.reset()
        self.result_page.reset()
        self.show_waiting()

    @Slot()
    def _request_capture_home(self) -> None:
        if self._thread is None:
            if not self._is_busy():
                self.return_home_after_result()
            return
        confirmed = ask_user_confirmation(
            self,
            window_title="촬영 중단",
            heading="촬영을 중단하고 처음으로 돌아갈까요?",
            body="",
            accept_text="처음으로",
        )
        if confirmed:
            self.cancel_capture_and_return_home()

    def cancel_capture_and_return_home(self) -> bool:
        if self._thread is None or self._worker is None:
            return False
        self._return_home_after_capture = True
        self.shooting_page.set_home_enabled(False)
        self._worker.cancel()
        self._logger.info("사용자가 촬영 중 처음으로 복귀 요청")
        return True

    def _start_live_view(self) -> None:
        try:
            self._camera.start_live_view()
        except Exception:
            self._logger.exception("Live View 시작 실패 (촬영은 계속 진행)")
        if self.config.mock_camera or not self.config.live_view_enabled:
            return
        self._last_live_view_frame_at = None
        if self._live_view_thread is not None:
            self._logger.warning("이전 Live View 작업이 종료 중이므로 새 미리보기를 건너뜁니다")
            return
        thread = QThread(self)
        worker = LiveViewWorker()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.frame_received.connect(self._on_live_view_frame)
        worker.warning.connect(self._on_live_view_warning)
        worker.finished.connect(thread.quit, Qt.ConnectionType.DirectConnection)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(lambda: self._on_live_view_thread_finished(thread))
        thread.finished.connect(thread.deleteLater)
        self._live_view_thread = thread
        self._live_view_worker = worker
        self._live_view_showing = True
        thread.start()

    @Slot(bytes)
    def _on_live_view_frame(self, jpeg: bytes) -> None:
        if self._live_view_showing and self.stack.currentWidget() is self.shooting_page:
            self._last_live_view_frame_at = time.monotonic()
            self.shooting_page.preview.set_live_view_frame(jpeg)
            if self._worker is not None:
                self._worker.notify_live_view_frame()

    @Slot(str)
    def _on_live_view_warning(self, message: str) -> None:
        self._logger.warning("%s", message)

    def _on_live_view_thread_finished(self, thread: QThread) -> None:
        if self._live_view_thread is thread:
            self._live_view_thread = None
            self._live_view_worker = None
            self._live_view_showing = False

    def _stop_live_view(self) -> None:
        if self._live_view_thread is not None:
            self._logger.info("LiveView stop requested: frame_age=%s", self._live_view_frame_age())
        self._live_view_showing = False
        self._last_live_view_frame_at = None
        if self._live_view_worker is not None:
            self._live_view_worker.stop()
        self.shooting_page.preview.clear_live_view()
        try:
            self._camera.stop_live_view()
        except Exception:
            self._logger.exception("Live View 종료 실패")

    @Slot()
    def start_print(self) -> None:
        if (
            self._print_thread is not None
            or self._current_result_path is None
            or not self.result_page.can_print_selected_copies()
        ):
            return
        requested_copies = self.result_page.selected_print_copies
        if self.result_page.is_reprint:
            confirmed = self._confirm_reprint(requested_copies)
        else:
            confirmed = self._confirm_print(requested_copies)
        if not confirmed:
            return
        self._current_print_copies = requested_copies
        self.result_page.begin_print()
        self._pending_print_success = False
        self._pending_print_error = ""

        thread = QThread(self)
        worker = PrintWorker(
            self._printer, self._current_result_path, self._current_print_copies
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.completed.connect(self._on_print_completed)
        worker.failed.connect(self._on_print_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_print_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._print_thread = thread
        self._print_worker = worker
        thread.start()

    def _confirm_print(self, copies: int) -> bool:
        return ask_user_confirmation(
            self,
            window_title="인쇄",
            heading="인쇄할까요?",
            body=self.result_page.print_confirmation_text(copies),
            accept_text="인쇄",
        )

    def _confirm_reprint(self, copies: int) -> bool:
        return ask_user_confirmation(
            self,
            window_title="재인쇄",
            heading="재인쇄할까요?",
            body=self.result_page.reprint_confirmation_text(copies),
            accept_text="재인쇄",
        )

    @Slot()
    def _on_print_completed(self) -> None:
        self._pending_print_success = True

    @Slot(str)
    def _on_print_failed(self, message: str) -> None:
        self._pending_print_error = message

    @Slot()
    def _on_print_thread_finished(self) -> None:
        self._print_thread = None
        self._print_worker = None
        if self._pending_print_success:
            self.result_page.finish_print(
                self.config.printer_mode == "mock", self._current_print_copies
            )
        else:
            self.result_page.fail_print(
                self._pending_print_error or "인쇄를 완료하지 못했습니다."
            )
        self._pending_print_success = False
        self._pending_print_error = ""

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self._toggle_fullscreen()
            return
        super().keyPressEvent(event)

    def _confirm_close(self) -> bool:
        return ask_user_confirmation(
            self,
            window_title="프로그램 종료",
            heading="프로그램을 종료할까요?",
            body="진행 중인 작업은 완료되지 않을 수 있습니다. 이미 저장된 사진은 보존됩니다.",
            accept_text="종료",
            default_accept=True,
        )

    def _finish_thread_for_exit(
        self, thread: QThread | None, label: str, timeout_ms: int = 3000
    ) -> None:
        if thread is None:
            return
        thread.quit()
        if not thread.wait(timeout_ms):
            self._logger.error("%s 작업이 제한 시간 안에 종료되지 않아 프로세스를 종료함", label)
            os._exit(1)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        self._apply_cursor_visibility(force_visible=True)
        if not self._confirm_close():
            self._apply_cursor_visibility()
            event.ignore()
            return
        for thread, _worker in tuple(self._upload_jobs.values()):
            thread.quit()
            if not thread.wait(12000):
                self._logger.warning("QR 업로드 종료 대기 중; 창 종료를 보류합니다")
                event.ignore()
                return
        if self._worker is not None:
            self._worker.cancel()
        self._finish_thread_for_exit(self._thread, "촬영")
        self._finish_thread_for_exit(self._print_thread, "인쇄")
        self._finish_thread_for_exit(self._compose_thread, "합성")
        self._finish_thread_for_exit(self._frame_preview_thread, "프레임 미리보기")
        self._finish_thread_for_exit(self._large_preview_thread, "큰 프레임 미리보기")
        self._finish_thread_for_exit(
            self._selection_preview_thread, "사진 선택 미리보기"
        )
        self._composer.clear_preview_caches()
        self._finish_thread_for_exit(self._camera_thread, "카메라 연결 확인")
        self._stop_live_view()
        self._finish_thread_for_exit(self._live_view_thread, "Live View", 2500)
        self._camera.disconnect()
        self._camera_state = CameraState.DISCONNECTED
        self._printer.disconnect()
        self._apply_cursor_visibility(force_visible=True)
        event.accept()
