from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol
from urllib.request import Request, urlopen
from urllib.parse import urlparse


MAX_JPEG_BYTES = 6 * 1024 * 1024


@dataclass(frozen=True)
class DownloadInfo:
    download_url: str
    expires_at: datetime
    object_id: str


class PhotoUploadError(Exception):
    """An optional QR delivery failed; the local print is still usable."""


class PhotoUploader(Protocol):
    def upload(self, result_path: Path) -> DownloadInfo: ...


class HttpPhotoUploader:
    def __init__(self, endpoint: str, device_key: str, timeout_seconds: float = 8) -> None:
        parsed_endpoint = urlparse(endpoint)
        if parsed_endpoint.scheme != "https" or not parsed_endpoint.netloc:
            raise ValueError("QR 업로드 주소는 HTTPS여야 합니다.")
        if not device_key:
            raise ValueError("QR 기기 인증키가 없습니다.")
        self._endpoint = endpoint
        self._device_key = device_key
        self._timeout_seconds = timeout_seconds

    def upload(self, result_path: Path) -> DownloadInfo:
        try:
            size = result_path.stat().st_size
            if size > MAX_JPEG_BYTES or size < 16:
                raise PhotoUploadError("image_size")
            jpeg = result_path.read_bytes()
            if not jpeg.startswith(b"\xff\xd8") or not jpeg.endswith(b"\xff\xd9"):
                raise PhotoUploadError("invalid_jpeg")
            request = Request(
                self._endpoint,
                data=jpeg,
                headers={
                    "Content-Type": "image/jpeg",
                    "X-PhotoBooth-Key": self._device_key,
                },
                method="POST",
            )
            with urlopen(request, timeout=self._timeout_seconds) as response:
                if response.status != 201:
                    raise PhotoUploadError("unexpected_status")
                payload = response.read(16 * 1024 + 1)
            if len(payload) > 16 * 1024:
                raise PhotoUploadError("response_too_large")
            data = json.loads(payload)
            url = data["download_url"]
            expires_at = data["expires_at"]
            object_id = data["object_id"]
            parsed_url = urlparse(url) if isinstance(url, str) else None
            if (
                not isinstance(url, str)
                or parsed_url.scheme != "https"
                or not parsed_url.netloc
                or not isinstance(object_id, str)
                or not object_id
            ):
                raise PhotoUploadError("invalid_response")
            return DownloadInfo(
                download_url=url,
                expires_at=datetime.fromisoformat(expires_at.replace("Z", "+00:00")),
                object_id=object_id,
            )
        except PhotoUploadError:
            raise
        except Exception as exc:
            # Never propagate an exception containing a signed URL or credential to logs.
            raise PhotoUploadError(type(exc).__name__) from None


class MockPhotoUploader:
    def __init__(self, download_url: str = "https://example.invalid/photo.jpg") -> None:
        self.download_url = download_url
        self.uploaded_paths: list[Path] = []

    def upload(self, result_path: Path) -> DownloadInfo:
        self.uploaded_paths.append(result_path)
        return DownloadInfo(
            self.download_url,
            datetime.fromisoformat("2030-01-01T00:00:00+00:00"),
            "mock-photo",
        )
