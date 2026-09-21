from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from photo.composer import PhotoComposer


class PhotoSelectionPreviewWorker(QObject):
    """Render one photo-selection preview away from the GUI thread."""

    completed = Signal(str, str, bytes)
    failed = Signal(str, str, str)
    finished = Signal()

    def __init__(
        self,
        composer: PhotoComposer,
        request_id: str,
        session_id: str,
        source_paths: list[Path],
        layout_id: str,
        frame_id: str,
    ) -> None:
        super().__init__()
        self._composer = composer
        self._request_id = request_id
        self._session_id = session_id
        self._source_paths = list(source_paths)
        self._layout_id = layout_id
        self._frame_id = frame_id

    @Slot()
    def run(self) -> None:
        try:
            image = self._composer.render_preview(
                self._source_paths,
                self._layout_id,
                self._frame_id,
                self._composer.canvas_size,
                cache_session_id=self._session_id,
            )
            try:
                data = BytesIO()
                image.save(data, format="PNG")
                self.completed.emit(
                    self._request_id, self._session_id, data.getvalue()
                )
            finally:
                image.close()
        except Exception as exc:
            self.failed.emit(self._request_id, self._session_id, str(exc))
        finally:
            self.finished.emit()
