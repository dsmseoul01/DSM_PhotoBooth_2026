from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Slot
from PySide6.QtGui import QCloseEvent, QKeyEvent
from PySide6.QtWidgets import QMainWindow, QStackedWidget

from camera.base import CameraController
from camera.mock_controller import MockCameraController
from core.config import AppConfig
from core.session import SessionManager
from photo.composer import PhotoComposer
from printer.base import PrinterController
from printer.mock_controller import MockPrinterController
from ui.frame_selection_page import FrameSelectionPage
from ui.result_page import ResultPage
from ui.shooting_page import ShootingPage
from ui.styles import APP_STYLE
from ui.waiting_page import WaitingPage
from workers.capture_worker import CaptureWorker
from workers.print_worker import PrintWorker


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.config = config
        self._logger = logging.getLogger("dsm_photo_booth")
        self._thread: QThread | None = None
        self._worker: CaptureWorker | None = None
        self._print_thread: QThread | None = None
        self._print_worker: PrintWorker | None = None
        self._pending_result_path: Path | None = None
        self._pending_capture_error = ""
        self._pending_print_success = False
        self._pending_print_error = ""
        self._current_result_path: Path | None = None
        self._printed_current_result = False
        self._selected_layout_id = config.default_layout_id
        self._session_manager = SessionManager(config.session_directory)
        self._camera = self._make_camera()
        self._printer = self._make_printer()
        self._composer = PhotoComposer(
            (config.output_width, config.output_height),
            config.output_dpi,
            config.jpeg_quality,
            config.layouts,
            config.frame_path,
        )

        self.setWindowTitle("DSM PHOTO BOOTH")
        self.resize(1100, 800)
        self.setMinimumSize(800, 600)
        self.setStyleSheet(APP_STYLE)

        self.stack = QStackedWidget()
        self.waiting_page = WaitingPage()
        self.frame_selection_page = FrameSelectionPage()
        self.shooting_page = ShootingPage()
        self.result_page = ResultPage()
        self.stack.addWidget(self.waiting_page)
        self.stack.addWidget(self.frame_selection_page)
        self.stack.addWidget(self.shooting_page)
        self.stack.addWidget(self.result_page)
        self.setCentralWidget(self.stack)

        self.waiting_page.start_requested.connect(self.show_frame_selection)
        self.frame_selection_page.back_requested.connect(self.show_waiting)
        self.frame_selection_page.capture_requested.connect(self.start_capture)
        self.result_page.retake_requested.connect(self.show_frame_selection)
        self.result_page.print_requested.connect(self.start_print)
        self._connect_camera()
        self._connect_printer()
        self.show_waiting()

    def _make_camera(self) -> CameraController:
        if self.config.camera_mode != "mock":
            raise RuntimeError(
                "이번 2차 버전은 camera_mode=mock만 지원합니다. "
                "실제 digiCamControl 어댑터는 다음 단계에서 추가합니다."
            )
        return MockCameraController(
            self.config.mock_source_directory,
            self.config.mock_capture_delay_ms,
        )

    def _make_printer(self) -> PrinterController:
        if self.config.printer_mode != "mock":
            raise RuntimeError(
                "이번 2차 버전은 printer_mode=mock만 지원합니다. "
                "실제 Windows 프린터 어댑터는 다음 단계에서 추가합니다."
            )
        return MockPrinterController(self.config.mock_print_delay_ms)

    def _connect_camera(self) -> None:
        try:
            self._camera.connect()
            connected = self._camera.is_connected()
            self.waiting_page.set_camera_status(connected, self.config.mock_camera)
        except Exception:
            self._logger.exception("카메라 연결 실패")
            self.waiting_page.set_camera_status(False)
            self.waiting_page.show_error("카메라를 연결할 수 없습니다. 관리자에게 알려 주세요.")

    def _connect_printer(self) -> None:
        try:
            self._printer.connect()
            self.waiting_page.set_printer_status(
                self._printer.is_available(), self.config.printer_mode == "mock"
            )
        except Exception:
            self._logger.exception("프린터 연결 실패")
            self.waiting_page.set_printer_status(False)

    @Slot()
    def show_waiting(self) -> None:
        if self._thread is not None or self._print_thread is not None:
            return
        self.waiting_page.show_error("")
        self.waiting_page.set_camera_status(
            self._camera.is_connected(), self.config.mock_camera
        )
        self.waiting_page.set_printer_status(
            self._printer.is_available(), self.config.printer_mode == "mock"
        )
        self.stack.setCurrentWidget(self.waiting_page)

    @Slot()
    def show_frame_selection(self) -> None:
        if self._thread is not None or self._print_thread is not None:
            return
        self.frame_selection_page.reset_selection(self.config.default_layout_id)
        self.stack.setCurrentWidget(self.frame_selection_page)

    @Slot(str)
    def start_capture(self, layout_id: str | None = None) -> None:
        if self._thread is not None or self._print_thread is not None:
            return
        selected_layout_id = layout_id or self.frame_selection_page.selected_layout_id
        try:
            self.config.layout_for(selected_layout_id)
        except ValueError:
            self._logger.exception("지원하지 않는 레이아웃 선택: %s", selected_layout_id)
            return
        self._selected_layout_id = selected_layout_id
        self._pending_result_path = None
        self._pending_capture_error = ""
        try:
            session = self._session_manager.create()
        except Exception:
            self._logger.exception("세션 생성 실패")
            self.waiting_page.show_error(
                "사진 저장 폴더를 만들 수 없습니다. 저장 공간과 권한을 확인해 주세요."
            )
            return

        self.shooting_page.update_countdown(
            self.config.countdown_seconds, 1, self.config.photo_count
        )
        self.stack.setCurrentWidget(self.shooting_page)

        thread = QThread(self)
        worker = CaptureWorker(
            self.config,
            self._camera,
            self._composer,
            session,
            self._selected_layout_id,
        )
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.countdown_changed.connect(self.shooting_page.update_countdown)
        worker.photo_saved.connect(self._on_photo_saved)
        worker.completed.connect(self._on_capture_completed)
        worker.failed.connect(self._on_capture_failed)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._thread = thread
        self._worker = worker
        thread.start()

    @Slot(int, str)
    def _on_photo_saved(self, number: int, path: str) -> None:
        self._logger.info("%s번째 사진 저장 확인: %s", number, path)
        self.shooting_page.show_processing()

    @Slot(str)
    def _on_capture_completed(self, result_path: str) -> None:
        self._pending_result_path = Path(result_path)
        self._logger.info("결과 화면 준비: %s", result_path)

    @Slot(str)
    def _on_capture_failed(self, message: str) -> None:
        self._pending_capture_error = message

    @Slot()
    def _on_thread_finished(self) -> None:
        self._thread = None
        self._worker = None
        if self._pending_result_path is not None:
            self._current_result_path = self._pending_result_path
            self._printed_current_result = False
            layout_name = self._composer.layout_display_name(self._selected_layout_id)
            self.result_page.set_result(self._current_result_path, layout_name)
            self.stack.setCurrentWidget(self.result_page)
            self._pending_result_path = None
        elif self._pending_capture_error:
            self.waiting_page.show_error(self._pending_capture_error)
            self.waiting_page.set_camera_status(
                self._camera.is_connected(), self.config.mock_camera
            )
            self.stack.setCurrentWidget(self.waiting_page)
            self._pending_capture_error = ""

    @Slot()
    def start_print(self) -> None:
        if (
            self._print_thread is not None
            or self._current_result_path is None
            or self._printed_current_result
        ):
            return
        self.result_page.begin_print()
        self._pending_print_success = False
        self._pending_print_error = ""

        thread = QThread(self)
        worker = PrintWorker(self._printer, self._current_result_path)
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
            self._printed_current_result = True
            self.result_page.finish_print(self.config.printer_mode == "mock")
        else:
            self.result_page.fail_print(
                self._pending_print_error or "인쇄를 완료하지 못했습니다."
            )
        self._pending_print_success = False
        self._pending_print_error = ""

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.showNormal()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._worker is not None:
            self._worker.cancel()
        if self._thread is not None:
            self._thread.quit()
            if not self._thread.wait(3000):
                self._logger.error("촬영 작업이 제한 시간 안에 종료되지 않음")
                event.ignore()
                return
        if self._print_thread is not None:
            self._print_thread.quit()
            if not self._print_thread.wait(3000):
                self._logger.error("인쇄 작업이 제한 시간 안에 종료되지 않음")
                event.ignore()
                return
        self._camera.disconnect()
        self._printer.disconnect()
        event.accept()
