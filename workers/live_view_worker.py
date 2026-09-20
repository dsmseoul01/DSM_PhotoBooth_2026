from __future__ import annotations

import logging
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtGui import QImage

from camera.live_view_window import hide_dcc_live_view_window


def _retryable_start_failure(exc: Exception) -> bool:
    if isinstance(exc, HTTPError):
        return exc.code in {408, 429} or 500 <= exc.code <= 599
    if isinstance(exc, (TimeoutError, URLError, ConnectionError)):
        return True
    match = re.match(r"HTTP (\d{3}) from ", str(exc))
    if match:
        status = int(match.group(1))
        return status in {408, 429} or 500 <= status <= 599
    return False


class LiveViewWorker(QObject):
    """Read DCC's optional localhost JPEG preview, never its capture path."""

    frame_received = Signal(bytes)
    warning = Signal(str)
    finished = Signal()

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:5513",
        interval_ms: int = 200,
        window_hider=None,
    ) -> None:
        super().__init__()
        self.base_url = base_url.rstrip("/")
        self.interval_ms = interval_ms
        self._stop_requested = threading.Event()
        self._opener = build_opener(ProxyHandler({}))
        self._logger = logging.getLogger("dsm_photo_booth")
        self._window_hider = window_hider or hide_dcc_live_view_window

    def _get(self, suffix: str, timeout: float, limit: int) -> tuple[bytes, int, str, float]:
        endpoint = self.base_url + suffix
        request = Request(
            endpoint,
            headers={"Cache-Control": "no-cache", "Pragma": "no-cache"},
        )
        started = time.monotonic()
        try:
            with self._opener.open(request, timeout=timeout) as response:
                status = response.status
                content_type = response.headers.get("Content-Type", "")
                data = response.read(limit + 1)
        except Exception as exc:
            self._logger.warning("LiveView fetch failed: endpoint=%s, error=%s", endpoint, exc)
            raise
        elapsed_ms = (time.monotonic() - started) * 1000
        if status != 200:
            raise OSError(f"HTTP {status} from {endpoint}")
        if not data or len(data) > limit:
            raise OSError(
                f"Live View 응답 크기 오류: endpoint={endpoint}, "
                f"http_status={status}, content_type={content_type}, "
                f"bytes={len(data)}, limit={limit}"
            )
        return data, status, content_type, elapsed_ms

    @Slot()
    def run(self) -> None:
        started = False
        try:
            # This runs only after capture preflight. Never use RemoteCmd or its
            # command lock for preview; a short HTTP failure must not block a shutter.
            self._logger.info("LiveView start requested: endpoint=%s", self.base_url)
            for attempt in (1, 2):
                try:
                    data, status, content_type, elapsed_ms = self._get(
                        "/?CMD=LiveViewWnd_Show", 0.75, 16_384
                    )
                    if attempt == 2:
                        self._logger.info("LiveView start retry succeeded")
                    break
                except Exception as exc:
                    if attempt == 1:
                        self._logger.warning("LiveView first start failed: %s", exc)
                        if _retryable_start_failure(exc):
                            self._logger.info("LiveView start retry beginning after 0.2s")
                            if self._stop_requested.wait(0.2):
                                return
                            continue
                    else:
                        self._logger.warning("LiveView start retry failed: %s", exc)
                    raise
            started = True
            self._logger.info(
                "LiveView start: endpoint=%s/?CMD=LiveViewWnd_Show, "
                "http_status=%s, content_type=%s, bytes=%s, elapsed_ms=%.0f",
                self.base_url, status, content_type, len(data), elapsed_ms,
            )
            hidden_window = self._window_hider()
            self._logger.info("LiveView external window hidden: %s", hidden_window)
            failures = 0
            warned = False
            frame_number = 0
            last_frame_at: float | None = None
            while not self._stop_requested.is_set():
                try:
                    frame, status, content_type, elapsed_ms = self._get(
                        "/liveview.jpg", 0.45, 2_000_000
                    )
                    if not frame.startswith(b"\xff\xd8") or not frame.endswith(b"\xff\xd9"):
                        raise OSError("JPEG 프레임이 완전하지 않습니다")
                    image = QImage.fromData(frame, "JPEG")
                    if image.isNull():
                        raise OSError("Qt JPEG decode 실패")
                    now = time.monotonic()
                    frame_number += 1
                    interval_ms = (now - last_frame_at) * 1000 if last_frame_at else 0
                    last_frame_at = now
                    if frame_number <= 5 or frame_number % 25 == 0:
                        self._logger.info(
                            "LiveView frame: endpoint=%s/liveview.jpg, frame=%03d, "
                            "http_status=%s, content_type=%s, bytes=%s, "
                            "decode=success, dimensions=%sx%s, fetch_ms=%.0f, interval_ms=%.0f",
                            self.base_url, frame_number, status, content_type,
                            len(frame), image.width(), image.height(), elapsed_ms,
                            interval_ms,
                        )
                    if failures:
                        self._logger.info(
                            "LiveView frame polling recovered: previous_failures=%s, frame=%s",
                            failures, frame_number,
                        )
                    self.frame_received.emit(frame)
                    failures = 0
                    warned = False
                except Exception as exc:
                    failures += 1
                    if failures <= 5 or failures % 25 == 0:
                        self._logger.warning(
                            "LiveView frame fetch failed: endpoint=%s/liveview.jpg, "
                            "consecutive=%s, error=%s", self.base_url, failures, exc,
                        )
                    if failures >= 5 and not warned:
                        self.warning.emit("카메라 미리보기가 끊겼습니다. 촬영은 계속됩니다.")
                        warned = True
                # A shutter can briefly black out the preview. Do not issue a
                # Hide command during capture merely because frames disappeared.
                delay = max(self.interval_ms / 1000, 1.0) if failures >= 5 else self.interval_ms / 1000
                self._stop_requested.wait(delay)
        except Exception as exc:
            self._logger.warning("Live View 시작/갱신 실패 (촬영은 계속): %s", exc)
            self.warning.emit("카메라 미리보기를 표시할 수 없습니다. 촬영은 계속됩니다.")
        finally:
            if started:
                try:
                    data, status, content_type, elapsed_ms = self._get(
                        "/?CMD=LiveViewWnd_Hide", 0.75, 16_384
                    )
                    self._logger.info(
                        "LiveView stop: endpoint=%s/?CMD=LiveViewWnd_Hide, "
                        "http_status=%s, content_type=%s, bytes=%s, elapsed_ms=%.0f",
                        self.base_url, status, content_type, len(data), elapsed_ms,
                    )
                except Exception as exc:
                    self._logger.warning("Live View 종료 요청 실패: %s", exc)
            self.finished.emit()

    def stop(self) -> None:
        self._stop_requested.set()
