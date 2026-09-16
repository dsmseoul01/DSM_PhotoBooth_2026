from __future__ import annotations

import logging
import shutil
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from camera.base import CameraController, CameraError


class MockCameraController(CameraController):
    def __init__(self, source_directory: Path, capture_delay_ms: int = 150) -> None:
        self.source_directory = source_directory
        self.capture_delay_ms = capture_delay_ms
        self._connected = False
        self._live_view_active = False
        self.live_view_start_count = 0
        self.live_view_stop_count = 0
        self._capture_index = 0
        self._logger = logging.getLogger("dsm_photo_booth")

    def connect(self) -> None:
        self._connected = True
        self._logger.info("Mock 카메라 연결 성공")

    def disconnect(self) -> None:
        self.stop_live_view()
        self._connected = False
        self._logger.info("Mock 카메라 연결 해제")

    def is_connected(self) -> bool:
        return self._connected

    def start_live_view(self) -> None:
        if not self._connected:
            raise CameraError("카메라가 연결되어 있지 않습니다.")
        if self._live_view_active:
            return
        self._live_view_active = True
        self.live_view_start_count += 1
        self._logger.info("Mock Live View 시작")

    def stop_live_view(self) -> None:
        if not self._live_view_active:
            return
        self._live_view_active = False
        self.live_view_stop_count += 1
        self._logger.info("Mock Live View 종료")

    def is_live_view_active(self) -> bool:
        return self._live_view_active

    def capture(self, target_path: Path) -> Path:
        if not self._connected:
            raise CameraError("카메라가 연결되어 있지 않습니다.")

        target_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = target_path.with_suffix(".jpg.part")
        try:
            if self.capture_delay_ms:
                time.sleep(self.capture_delay_ms / 1000)
            sources = self._source_images()
            if sources:
                shutil.copyfile(sources[self._capture_index % len(sources)], temporary_path)
            else:
                self._create_placeholder(temporary_path, self._capture_index + 1)
            with Image.open(temporary_path) as image:
                image.verify()
            temporary_path.replace(target_path)
            self._capture_index += 1
            self._logger.info("Mock 촬영 파일 저장: %s", target_path)
            return target_path
        except Exception as exc:
            temporary_path.unlink(missing_ok=True)
            raise CameraError(f"Mock 촬영 파일을 만들지 못했습니다: {exc}") from exc

    def _source_images(self) -> list[Path]:
        if not self.source_directory.exists():
            return []
        return sorted(
            path
            for path in self.source_directory.iterdir()
            if path.suffix.lower() in {".jpg", ".jpeg", ".png"} and path.is_file()
        )

    @staticmethod
    def _create_placeholder(path: Path, number: int) -> None:
        palettes = [
            ((35, 55, 95), (244, 190, 80)),
            ((72, 42, 84), (239, 135, 132)),
            ((27, 89, 91), (145, 216, 196)),
            ((84, 67, 38), (246, 209, 111)),
        ]
        background, accent = palettes[(number - 1) % len(palettes)]
        image = Image.new("RGB", (1600, 1067), background)
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((130, 110, 1470, 957), radius=80, fill=accent)
        draw.ellipse((570, 220, 1030, 680), fill=(250, 246, 237))
        draw.rectangle((460, 650, 1140, 900), fill=(250, 246, 237))
        font = ImageFont.load_default(size=72)
        caption = f"DSM MOCK PHOTO {number}"
        box = draw.textbbox((0, 0), caption, font=font)
        draw.text(
            ((1600 - (box[2] - box[0])) / 2, 30),
            caption,
            fill="white",
            font=font,
        )
        image.save(path, "JPEG", quality=94)
