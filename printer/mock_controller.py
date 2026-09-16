from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from PIL import Image

from printer.base import PrinterController, PrinterError


class MockPrinterController(PrinterController):
    def __init__(self, print_delay_ms: int = 700) -> None:
        self.print_delay_ms = print_delay_ms
        self.print_count = 0
        self.print_jobs = 0
        self.last_copy_count = 0
        self.last_printed_path: Path | None = None
        self._connected = False
        self._printing = False
        self._lock = threading.Lock()
        self._logger = logging.getLogger("dsm_photo_booth")

    def connect(self) -> None:
        self._connected = True
        self._logger.info("Mock 프린터 연결 성공")

    def disconnect(self) -> None:
        self._connected = False
        self._logger.info("Mock 프린터 연결 해제")

    def is_available(self) -> bool:
        return self._connected and not self._printing

    def print_image(self, image_path: Path, copies: int = 1) -> None:
        if copies < 1:
            raise PrinterError("인쇄 매수는 1장 이상이어야 합니다.")
        with self._lock:
            if not self._connected:
                raise PrinterError("프린터가 연결되어 있지 않습니다.")
            if self._printing:
                raise PrinterError("이미 인쇄 작업이 진행 중입니다.")
            self._printing = True

        try:
            if not image_path.is_file():
                raise PrinterError(f"인쇄할 결과 이미지가 없습니다: {image_path}")
            with Image.open(image_path) as image:
                image.verify()
            self._logger.info("Mock 인쇄 요청: copies=%s, path=%s", copies, image_path)
            if self.print_delay_ms:
                time.sleep(self.print_delay_ms / 1000)
            self.last_printed_path = image_path
            self.last_copy_count = copies
            self.print_count += copies
            self.print_jobs += 1
            self._logger.info("Mock 인쇄 성공: copies=%s, path=%s", copies, image_path)
        except PrinterError:
            raise
        except Exception as exc:
            raise PrinterError(f"Mock 인쇄에 실패했습니다: {exc}") from exc
        finally:
            with self._lock:
                self._printing = False
