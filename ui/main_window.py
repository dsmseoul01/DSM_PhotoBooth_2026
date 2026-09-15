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
from ui.result_page import ResultPage
from ui.shooting_page import ShootingPage
from ui.styles import APP_STYLE
from ui.waiting_page import WaitingPage
from workers.capture_worker import CaptureWorker


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig) -> None:
        super().__init__()
        self.config = config
        self._logger = logging.getLogger("dsm_photo_booth")
        self._thread: QThread | None = None
        self._worker: CaptureWorker | None = None
        self._session_manager = SessionManager(config.session_directory)
        self._camera = self._make_camera()
        self._composer = PhotoComposer(
            (config.output_width, config.output_height),
            config.output_dpi,
            config.jpeg_quality,
            config.layout,
            config.frame_path,
        )

        self.setWindowTitle("DSM PHOTO BOOTH")
        self.resize(1100, 800)
        self.setMinimumSize(800, 600)
        self.setStyleSheet(APP_STYLE)

        self.stack = QStackedWidget()
        self.waiting_page = WaitingPage()
        self.shooting_page = ShootingPage()
        self.result_page = ResultPage()
        self.stack.addWidget(self.waiting_page)
        self.stack.addWidget(self.shooting_page)
        self.stack.addWidget(self.result_page)
        self.setCentralWidget(self.stack)

        self.waiting_page.start_requested.connect(self.start_capture)
        self.result_page.retake_requested.connect(self.show_waiting)
        self._connect_camera()
        self.show_waiting()

    def _make_camera(self) -> CameraController:
        if not self.config.mock_camera:
            raise RuntimeError(
                "이번 1차 버전은 mock_camera=true만 지원합니다. "
                "실제 digiCamControl 어댑터는 다음 단계에서 추가합니다."
            )
        return MockCameraController(
            self.config.mock_source_directory,
            self.config.mock_capture_delay_ms,
        )

    def _connect_camera(self) -> None:
        try:
            self._camera.connect()
            connected = self._camera.is_connected()
            self.waiting_page.set_camera_status(connected, self.config.mock_camera)
        except Exception:
            self._logger.exception("카메라 연결 실패")
            self.waiting_page.set_camera_status(False)
            self.waiting_page.show_error("카메라를 연결할 수 없습니다. 관리자에게 알려 주세요.")

    @Slot()
    def show_waiting(self) -> None:
        if self._thread is not None:
            return
        self.waiting_page.show_error("")
        self.waiting_page.set_camera_status(
            self._camera.is_connected(), self.config.mock_camera
        )
        self.stack.setCurrentWidget(self.waiting_page)

    @Slot()
    def start_capture(self) -> None:
        if self._thread is not None:
            return
        try:
            session = self._session_manager.create()
        except Exception:
            self._logger.exception("세션 생성 실패")
            self.waiting_page.show_error(
                "사진 저장 폴더를 만들 수 없습니다. 저장 공간과 권한을 확인해 주세요."
            )
            return

        self.shooting_page.update_countdown(
            self.config.countdown_start, 1, self.config.photo_count
        )
        self.stack.setCurrentWidget(self.shooting_page)

        thread = QThread(self)
        worker = CaptureWorker(
            self.config, self._camera, self._composer, session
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
        self.result_page.set_result(Path(result_path))
        self.stack.setCurrentWidget(self.result_page)

    @Slot(str)
    def _on_capture_failed(self, message: str) -> None:
        self.waiting_page.show_error(message)
        self.stack.setCurrentWidget(self.waiting_page)

    @Slot()
    def _on_thread_finished(self) -> None:
        self._thread = None
        self._worker = None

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
        self._camera.disconnect()
        event.accept()
