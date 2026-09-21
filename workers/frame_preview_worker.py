from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, Signal, Slot

from photo.composer import PhotoComposer


class FramePreviewWorker(QObject):
    """Builds reusable frame-only thumbnails away from the GUI thread."""

    completed = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(
        self,
        composer: PhotoComposer,
        layout_id: str,
        frames: list[dict[str, Any]],
    ) -> None:
        super().__init__()
        self._composer = composer
        self._layout_id = layout_id
        self._frames = list(frames)

    @Slot()
    def run(self) -> None:
        previews: dict[str, bytes] = {}
        try:
            for frame in self._frames:
                frame_id = str(frame["id"])
                image = self._composer.render_frame_thumbnail(
                    self._layout_id,
                    frame_id,
                    (300, 450),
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


class LargeFramePreviewWorker(QObject):
    """Renders one selected photo/frame/filter preview off the GUI thread."""

    completed = Signal(str, str, str, bytes)
    failed = Signal(str, str, str, str)
    finished = Signal()

    def __init__(
        self,
        composer: PhotoComposer,
        request_id: str,
        source_paths: list[Path],
        layout_id: str,
        frame_id: str,
        filter_id: str,
    ) -> None:
        super().__init__()
        self._composer = composer
        self._request_id = request_id
        self._source_paths = list(source_paths)
        self._layout_id = layout_id
        self._frame_id = frame_id
        self._filter_id = filter_id

    @Slot()
    def run(self) -> None:
        try:
            image = self._composer.render_preview(
                self._source_paths,
                self._layout_id,
                self._frame_id,
                self._composer.canvas_size,
                self._filter_id,
                cache_session_id=self._request_id,
            )
            try:
                data = BytesIO()
                image.save(data, format="PNG")
                self.completed.emit(
                    self._request_id,
                    self._frame_id,
                    self._filter_id,
                    data.getvalue(),
                )
            finally:
                image.close()
        except Exception as exc:
            self.failed.emit(
                self._request_id,
                self._frame_id,
                self._filter_id,
                str(exc),
            )
        finally:
            self.finished.emit()
