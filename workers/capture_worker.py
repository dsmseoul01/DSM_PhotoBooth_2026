from __future__ import annotations

import logging
import threading
import time

from PySide6.QtCore import QObject, Signal, Slot

from camera.base import CameraController, CameraError
from core.config import AppConfig
from core.session import PhotoSession
from photo.composer import PhotoComposer
from photo.validation import validate_jpeg


class CaptureWorker(QObject):
    INITIAL_LIVE_VIEW_FRAME_TIMEOUT_SECONDS = 3.0
    INITIAL_AF_SETTLE_SECONDS = 0.2

    prepared = Signal()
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
        resume: bool = False,
        wait_for_shooting_screen: bool = False,
        initial_live_view_af: bool = False,
    ) -> None:
        super().__init__()
        self.config = config
        self.camera = camera
        self.composer = composer
        self.session = session
        self.layout_id = layout_id
        self.resume = resume
        self.wait_for_shooting_screen = wait_for_shooting_screen
        self.initial_live_view_af = initial_live_view_af and not resume
        self._shooting_screen_ready = threading.Event()
        self._live_view_frame_ready = threading.Event()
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
            if self.resume:
                self.camera.reconnect()

            targets = [
                self.session.original_path(number)
                for number in range(1, self.config.capture_count + 1)
            ]
            if any(not target.exists() for target in targets):
                # Connection/transfer settings are session-scoped. Repeating
                # these remote commands before every shutter added avoidable
                # delay and increased the chance of a stale DCC response.
                self.camera.prepare_capture()

            if self.wait_for_shooting_screen:
                self.prepared.emit()
                self._shooting_screen_ready.wait()
                if self._cancelled:
                    raise InterruptedError("촬영이 취소되었습니다.")

            initial_af_completed_at = None
            if self.initial_live_view_af:
                initial_af_completed_at = self._prepare_initial_live_view_af()

            for photo_number in range(1, self.config.capture_count + 1):
                if self._cancelled:
                    raise InterruptedError()
                target = self.session.original_path(photo_number)
                if target.exists():
                    if not self.resume:
                        raise CameraError("이미 존재하는 원본은 덮어쓸 수 없습니다.")
                    try:
                        validate_jpeg(target)
                    except Exception as exc:
                        raise CameraError("저장된 원본을 읽을 수 없습니다. 원본은 보존했으며 관리자 확인이 필요합니다.") from exc
                    captured.append(target)
                    continue
                countdown_seconds = (
                    self.config.first_countdown_seconds
                    if photo_number == 1
                    else self.config.countdown_seconds
                )
                if photo_number == 1 and initial_af_completed_at is not None:
                    self._logger.info(
                        "Initial Live View AF to first countdown: session=%s, elapsed=%.3fs",
                        self.session.session_id,
                        time.monotonic() - initial_af_completed_at,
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

                captured.append(self.camera.capture(target))
                self.photo_saved.emit(photo_number, str(target))

            if self._cancelled:
                raise InterruptedError()

            # Selection is always shown, even for exactly four captures, so the
            # guest controls the final slot order.
            self.selection_required.emit([str(path) for path in captured])
        except InterruptedError:
            self._logger.warning("촬영 흐름 취소: session=%s", self.session.session_id)
            self.failed.emit("촬영이 취소되었습니다. 이미 촬영된 사진은 보존되었습니다.")
        except CameraError as exc:
            self._logger.exception("카메라 촬영 실패: session=%s", self.session.session_id)
            self.failed.emit(str(exc))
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
        self._shooting_screen_ready.set()
        self._live_view_frame_ready.set()
        self.camera.cancel_pending_operation()

    def acknowledge_shooting_screen(self) -> None:
        self._shooting_screen_ready.set()

    def notify_live_view_frame(self) -> None:
        self._live_view_frame_ready.set()

    def _prepare_initial_live_view_af(self) -> float:
        if not self._live_view_frame_ready.wait(
            self.INITIAL_LIVE_VIEW_FRAME_TIMEOUT_SECONDS
        ):
            self._logger.warning(
                "Initial Live View AF skipped: session=%s, reason=no frame within %.1fs",
                self.session.session_id,
                self.INITIAL_LIVE_VIEW_FRAME_TIMEOUT_SECONDS,
            )
            return time.monotonic()
        if self._cancelled:
            raise InterruptedError("촬영이 취소되었습니다.")

        command = "do LiveView_Focus"
        started = time.monotonic()
        self._logger.info(
            "Initial Live View AF start: session=%s, command=%s",
            self.session.session_id, command,
        )
        try:
            self.camera.focus_live_view_once()
        except Exception:
            self._logger.exception(
                "Initial Live View AF failed (capture continues): session=%s, "
                "command=%s, elapsed=%.3fs",
                self.session.session_id, command, time.monotonic() - started,
            )
        else:
            self._logger.info(
                "Initial Live View AF command accepted: session=%s, command=%s, "
                "elapsed=%.3fs",
                self.session.session_id, command, time.monotonic() - started,
            )
        completed_at = time.monotonic()
        self._interruptible_wait(int(self.INITIAL_AF_SETTLE_SECONDS * 1000))
        return completed_at

    def _interruptible_wait(self, milliseconds: int) -> None:
        deadline = time.monotonic() + milliseconds / 1000
        while not self._cancelled:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            time.sleep(min(remaining, 0.05))
        raise InterruptedError("촬영이 취소되었습니다.")
