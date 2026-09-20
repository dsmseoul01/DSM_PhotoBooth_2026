from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from photo.composer import PhotoComposer
from photo.filters import FILTER_NORMAL


class ComposeWorker(QObject):
    completed = Signal(str)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        composer: PhotoComposer,
        source_paths: list[Path],
        output_path: Path,
        layout_id: str,
        frame_id: str,
        filter_id: str = FILTER_NORMAL,
    ) -> None:
        super().__init__()
        self.composer = composer
        self.source_paths = list(source_paths)
        self.output_path = output_path
        self.layout_id = layout_id
        self.frame_id = frame_id
        self.filter_id = filter_id
        self._logger = logging.getLogger("dsm_photo_booth")

    @Slot()
    def run(self) -> None:
        try:
            result = self.composer.compose(
                self.source_paths,
                self.output_path,
                self.layout_id,
                self.frame_id,
                self.filter_id,
            )
            self.completed.emit(str(result))
        except Exception:
            self._logger.exception("선택 사진 합성 실패: %s", self.output_path)
            self.failed.emit(
                "선택한 사진을 합성하지 못했습니다. 원본 사진은 모두 보존되어 있습니다."
            )
        finally:
            self.finished.emit()
