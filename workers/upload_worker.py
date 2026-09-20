from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from core.photo_uploader import PhotoUploader, PhotoUploadError


def make_qr_png(download_url: str) -> bytes:
    import qrcode

    image = qrcode.make(download_url, box_size=7, border=3)
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


class UploadWorker(QObject):
    completed = Signal(str, object, bytes)
    failed = Signal(str, str)
    finished = Signal()

    def __init__(self, session_id: str, result_path: Path, uploader: PhotoUploader) -> None:
        super().__init__()
        self.session_id = session_id
        self.result_path = result_path
        self.uploader = uploader

    @Slot()
    def run(self) -> None:
        try:
            info = self.uploader.upload(self.result_path)
            qr_png = make_qr_png(info.download_url)
            self.completed.emit(self.session_id, info, qr_png)
        except PhotoUploadError as exc:
            self.failed.emit(self.session_id, str(exc))
        except Exception as exc:
            self.failed.emit(self.session_id, type(exc).__name__)
        finally:
            self.finished.emit()
