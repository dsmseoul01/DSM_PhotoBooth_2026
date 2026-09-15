from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps


class CompositionError(RuntimeError):
    pass


class PhotoComposer:
    """Composes photos from config-defined rectangles, independent of the UI."""

    def __init__(
        self,
        canvas_size: tuple[int, int],
        dpi: int,
        jpeg_quality: int,
        layout: dict[str, Any],
        frame_path: Path,
    ) -> None:
        self.canvas_size = canvas_size
        self.dpi = dpi
        self.jpeg_quality = jpeg_quality
        self.layout = layout
        self.frame_path = frame_path
        self._logger = logging.getLogger("dsm_photo_booth")

    def compose(self, source_paths: list[Path], output_path: Path) -> Path:
        slots = self._slots()
        if len(source_paths) != len(slots):
            raise CompositionError(
                f"사진 {len(slots)}장이 필요하지만 {len(source_paths)}장이 전달되었습니다."
            )

        background = self.layout.get("background_color", "#ffffff")
        canvas = Image.new("RGB", self.canvas_size, background)
        try:
            for source_path, rectangle in zip(source_paths, slots, strict=True):
                if not source_path.is_file():
                    raise CompositionError(f"원본 사진이 없습니다: {source_path}")
                x, y, width, height = rectangle
                with Image.open(source_path) as source:
                    source = ImageOps.exif_transpose(source).convert("RGB")
                    fitted = ImageOps.fit(
                        source,
                        (width, height),
                        method=Image.Resampling.LANCZOS,
                        centering=(0.5, 0.5),
                    )
                    canvas.paste(fitted, (x, y))

            self._draw_footer(canvas)
            self._apply_frame(canvas)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = output_path.with_suffix(".jpg.part")
            canvas.save(
                temporary_path,
                "JPEG",
                quality=self.jpeg_quality,
                dpi=(self.dpi, self.dpi),
                subsampling=0,
            )
            temporary_path.replace(output_path)
            self._logger.info("이미지 합성 성공: %s", output_path)
            return output_path
        except CompositionError:
            raise
        except Exception as exc:
            self._logger.exception("이미지 합성 실패")
            raise CompositionError(f"이미지 합성에 실패했습니다: {exc}") from exc
        finally:
            canvas.close()

    def _slots(self) -> list[tuple[int, int, int, int]]:
        raw_slots = self.layout.get("photo_slots", [])
        slots: list[tuple[int, int, int, int]] = []
        canvas_width, canvas_height = self.canvas_size
        for raw in raw_slots:
            if len(raw) != 4:
                raise CompositionError("photo_slots의 각 항목은 [x, y, width, height]여야 합니다.")
            rectangle = tuple(int(value) for value in raw)
            x, y, width, height = rectangle
            if x < 0 or y < 0 or width < 1 or height < 1:
                raise CompositionError("사진 배치 좌표가 올바르지 않습니다.")
            if x + width > canvas_width or y + height > canvas_height:
                raise CompositionError("사진 배치 영역이 캔버스를 벗어납니다.")
            slots.append(rectangle)
        if not slots:
            raise CompositionError("config.json에 photo_slots가 필요합니다.")
        return slots

    def _draw_footer(self, canvas: Image.Image) -> None:
        text = str(self.layout.get("footer_text", "DSM PHOTO BOOTH"))
        y = int(self.layout.get("footer_y", self.canvas_size[1] - 70))
        draw = ImageDraw.Draw(canvas)
        left, top, right, bottom = draw.textbbox((0, 0), text)
        draw.text(
            ((self.canvas_size[0] - (right - left)) / 2, y - (bottom - top) / 2),
            text,
            fill=self.layout.get("footer_color", "#202020"),
        )

    def _apply_frame(self, canvas: Image.Image) -> None:
        if not self.frame_path.is_file():
            return
        with Image.open(self.frame_path) as frame:
            overlay = frame.convert("RGBA")
            if overlay.size != self.canvas_size:
                overlay = overlay.resize(self.canvas_size, Image.Resampling.LANCZOS)
            canvas.paste(overlay, (0, 0), overlay)
