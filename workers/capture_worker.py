from __future__ import annotations

import logging
import time

from PySide6.QtCore import QObject, Signal, Slot

from camera.base import CameraController
from core.config import AppConfig
from core.session import PhotoSession
from photo.composer import PhotoComposer


class CaptureWorker(QObject):
    countdown_changed = Signal(int, int, int)
    photo_saved = Signal(int, str)
    completed = Signal(str)
    selection_required = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        config: AppConfig,
        camera: CameraController,
        composer: PhotoComposer,
        session: PhotoSession,
        layout_id: str,
    ) -> None:
        super().__init__()
        self.config = config
        self.camera = camera
        self.composer = composer
        self.session = session
        self.layout_id = layout_id
        self._cancelled = False
        self._logger = logging.getLogger("dsm_photo_booth")

    @Slot()
    def run(self) -> None:
        captured = []
        try:
            self._logger.info(
                "촬영 시작: session=%s, layout=%s",
                self.session.session_id,
                self.layout_id,
            )
            if not self.camera.is_connected():
                self.camera.connect()

            for photo_number in range(1, self.config.capture_count + 1):
                countdown_seconds = (
                    self.config.first_countdown_seconds
                    if photo_number == 1
                    else self.config.countdown_seconds
                )
                for remaining in range(countdown_seconds, -1, -1):
                    if self._cancelled:
                        raise InterruptedError("촬영이 취소되었습니다.")
                    self.countdown_changed.emit(
                        remaining, photo_number, self.config.capture_count
                    )
                    # 0 is the shutter cue: capture immediately, without another wait.
                    if remaining > 0:
                        self._interruptible_wait(self.config.countdown_interval_ms)

                target = self.session.original_path(photo_number)
                captured.append(self.camera.capture(target))
                self.photo_saved.emit(photo_number, str(target))

            # Selection is always shown, even for exactly four captures, so the
            # guest controls the final slot order.
            self.selection_required.emit([str(path) for path in captured])
        except InterruptedError:
            self._logger.warning("촬영 흐름 취소: session=%s", self.session.session_id)
            self.failed.emit("촬영이 취소되었습니다. 이미 촬영된 사진은 보존되었습니다.")
        except Exception:
            self._logger.exception("촬영 흐름 실패: session=%s", self.session.session_id)
            self.failed.emit(
                "촬영 또는 이미지 처리 중 문제가 발생했습니다. "
                "이미 촬영된 사진은 보존되었습니다. 관리자에게 알려 주세요."
            )
        finally:
            self.finished.emit()

    @Slot()
    def cancel(self) -> None:
        self._cancelled = True

    def _interruptible_wait(self, milliseconds: int) -> None:
        deadline = time.monotonic() + milliseconds / 1000
        while not self._cancelled:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(remaining, 0.05))
        raise InterruptedError("촬영이 취소되었습니다.")
