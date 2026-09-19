import logging
import time

from PySide6.QtCore import QObject, Signal, Slot

from camera.base import CameraController, TransientCameraError


class CameraStatusWorker(QObject):
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        camera: CameraController,
        *,
        max_failures: int = 8,
        initialization_timeout: float = 30,
        retry_interval: float = 1,
    ) -> None:
        super().__init__()
        self.camera = camera
        self.max_failures = max(1, max_failures)
        self.initialization_timeout = max(1, initialization_timeout)
        self.retry_interval = max(0, retry_interval)

    @Slot()
    def run(self) -> None:
        logger = logging.getLogger("dsm_photo_booth")
        started = time.monotonic()
        failures = 0
        recovered_from: Exception | None = None
        try:
            while True:
                try:
                    self.camera.check_ready()
                    if not self.camera.is_ready():
                        raise TransientCameraError(
                            "카메라 준비 상태를 확인하지 못했습니다."
                        )
                    logger.info(
                        "카메라 초기화 readiness 확인 완료: attempts=%s, elapsed=%.3fs",
                        failures + 1,
                        time.monotonic() - started,
                    )
                    break
                except Exception as exc:
                    recovered_from = exc
                    failures += 1
                    self.camera.disconnect()
                    elapsed = time.monotonic() - started
                    transient = isinstance(exc, TransientCameraError)
                    exhausted = (
                        failures >= self.max_failures
                        or elapsed >= self.initialization_timeout
                    )
                    if not transient or exhausted:
                        logger.error(
                            "카메라 초기화 최종 실패: attempts=%s, elapsed=%.3fs, "
                            "transient=%s, error=%s",
                            failures,
                            elapsed,
                            transient,
                            exc,
                            exc_info=True,
                        )
                        self.failed.emit(str(exc))
                        return
                    logger.warning(
                        "카메라 초기화 일시 실패, 준비 상태 유지 후 재시도: "
                        "attempt=%s/%s, elapsed=%.3fs, error=%s",
                        failures,
                        self.max_failures,
                        elapsed,
                        exc,
                    )
                    remaining = self.initialization_timeout - elapsed
                    time.sleep(min(self.retry_interval, max(0, remaining)))
            if recovered_from is not None:
                logger.info("카메라 readiness 확인이 일시 오류 후 복구되었습니다.")

            logger.info(
                "카메라 초기화 사이클 완료: attempts=%s, elapsed=%.3fs",
                failures + 1,
                time.monotonic() - started,
            )
        finally:
            self.finished.emit()
