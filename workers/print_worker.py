from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from printer.base import PrinterController, PrinterError


class PrintWorker(QObject):
    completed = Signal()
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self, printer: PrinterController, image_path: Path, copies: int = 1
    ) -> None:
        super().__init__()
        self.printer = printer
        self.image_path = image_path
        self.copies = copies
        self._logger = logging.getLogger("dsm_photo_booth")

    @Slot()
    def run(self) -> None:
        try:
            if not self.printer.is_available():
                raise RuntimeError("프린터를 사용할 수 없습니다.")
            self.printer.print_image(self.image_path, self.copies)
            self.completed.emit()
        except PrinterError as exc:
            self._logger.exception("인쇄 실패: %s", self.image_path)
            self.failed.emit(str(exc))
        except Exception:
            self._logger.exception("인쇄 실패: %s", self.image_path)
            self.failed.emit(
                "인쇄 중 문제가 발생했습니다. 결과 사진은 안전하게 보존되어 있습니다."
            )
        finally:
            self.finished.emit()
