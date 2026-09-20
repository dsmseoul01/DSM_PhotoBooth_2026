from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot

from photo.composer import PhotoComposer


class FramePreviewWorker(QObject):
    """Builds all design previews away from the GUI thread."""

    completed = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        composer: PhotoComposer,
        source_paths: list[Path],
        layout_id: str,
        frames: list[dict[str, Any]],
    ) -> None:
        super().__init__()
        self._composer = composer
        self._source_paths = list(source_paths)
        self._layout_id = layout_id
        self._frames = list(frames)

    @Slot()
    def run(self) -> None:
        previews: dict[str, bytes] = {}
        try:
            for frame in self._frames:
                frame_id = str(frame["id"])
                image = self._composer.render_preview(
                    self._source_paths,
                    self._layout_id,
                    frame_id,
                    self._composer.canvas_size,
                )
                try:
                    data = BytesIO()
                    image.save(data, format="PNG")
                    previews[frame_id] = data.getvalue()
                finally:
                    image.close()
            self.completed.emit(previews)
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            self.finished.emit()
