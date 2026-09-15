from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps


class CompositionError(RuntimeError):
    pass


class PhotoComposer:
    """Composes photos from config-defined rectangles, independent of the UI."""

    def __init__(
        self,
        canvas_size: tuple[int, int],
        dpi: int,
        jpeg_quality: int,
        layouts: dict[str, dict[str, Any]] | dict[str, Any],
        frame_path: Path,
    ) -> None:
        self.canvas_size = canvas_size
        self.dpi = dpi
        self.jpeg_quality = jpeg_quality
        if "photo_slots" in layouts:
            self.layouts = {"default": dict(layouts)}
        else:
            self.layouts = {
                str(layout_id): dict(layout)
                for layout_id, layout in layouts.items()
            }
        self.frame_path = frame_path
        self._logger = logging.getLogger("dsm_photo_booth")

    def compose(
        self,
        source_paths: list[Path],
        output_path: Path,
        layout_id: str | None = None,
    ) -> Path:
        layout_id, layout = self._layout(layout_id)
        slots = self._slots(layout)
        if len(source_paths) != len(slots):
            raise CompositionError(
                f"사진 {len(slots)}장이 필요하지만 {len(source_paths)}장이 전달되었습니다."
            )

        background = layout.get("background_color", "#ffffff")
        canvas = Image.new("RGB", self.canvas_size, background)
        try:
            prepared_sources = self._load_sources(source_paths)
            for offset_x, offset_y in self._copy_offsets(layout):
                for source, rectangle in zip(prepared_sources, slots, strict=True):
                    x, y, width, height = rectangle
                    fitted = ImageOps.fit(
                        source,
                        (width, height),
                        method=Image.Resampling.LANCZOS,
                        centering=(0.5, 0.5),
                    )
                    canvas.paste(fitted, (x + offset_x, y + offset_y))
                    fitted.close()
                self._draw_footer(canvas, layout, offset_x, offset_y)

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
            self._logger.info(
                "이미지 합성 성공: layout=%s, path=%s", layout_id, output_path
            )
            return output_path
        except CompositionError:
            raise
        except Exception as exc:
            self._logger.exception("이미지 합성 실패")
            raise CompositionError(f"이미지 합성에 실패했습니다: {exc}") from exc
        finally:
            for source in locals().get("prepared_sources", []):
                source.close()
            canvas.close()

    def layout_display_name(self, layout_id: str) -> str:
        _, layout = self._layout(layout_id)
        return str(layout.get("display_name", layout_id))

    def _layout(self, layout_id: str | None) -> tuple[str, dict[str, Any]]:
        selected_id = layout_id or next(iter(self.layouts), "")
        try:
            return selected_id, self.layouts[selected_id]
        except KeyError as exc:
            raise CompositionError(f"지원하지 않는 레이아웃입니다: {selected_id}") from exc

    def _load_sources(self, source_paths: list[Path]) -> list[Image.Image]:
        loaded: list[Image.Image] = []
        try:
            for source_path in source_paths:
                if not source_path.is_file():
                    raise CompositionError(f"원본 사진이 없습니다: {source_path}")
                with Image.open(source_path) as source:
                    loaded.append(ImageOps.exif_transpose(source).convert("RGB"))
            return loaded
        except Exception:
            for source in loaded:
                source.close()
            raise

    def _slots(self, layout: dict[str, Any]) -> list[tuple[int, int, int, int]]:
        raw_slots = layout.get("photo_slots", [])
        slots: list[tuple[int, int, int, int]] = []
        for raw in raw_slots:
            if len(raw) != 4:
                raise CompositionError("photo_slots의 각 항목은 [x, y, width, height]여야 합니다.")
            rectangle = tuple(int(value) for value in raw)
            x, y, width, height = rectangle
            if x < 0 or y < 0 or width < 1 or height < 1:
                raise CompositionError("사진 배치 좌표가 올바르지 않습니다.")
            slots.append(rectangle)
        if not slots:
            raise CompositionError("config.json에 photo_slots가 필요합니다.")
        return slots

    def _copy_offsets(self, layout: dict[str, Any]) -> list[tuple[int, int]]:
        raw_offsets = layout.get("copy_offsets", [[0, 0]])
        offsets: list[tuple[int, int]] = []
        canvas_width, canvas_height = self.canvas_size
        slots = self._slots(layout)
        for raw in raw_offsets:
            if len(raw) != 2:
                raise CompositionError("copy_offsets의 각 항목은 [x, y]여야 합니다.")
            offset = (int(raw[0]), int(raw[1]))
            for x, y, width, height in slots:
                if (
                    x + offset[0] < 0
                    or y + offset[1] < 0
                    or x + offset[0] + width > canvas_width
                    or y + offset[1] + height > canvas_height
                ):
                    raise CompositionError("사진 배치 영역이 캔버스를 벗어납니다.")
            offsets.append(offset)
        if not offsets:
            raise CompositionError("copy_offsets가 하나 이상 필요합니다.")
        return offsets

    def _draw_footer(
        self,
        canvas: Image.Image,
        layout: dict[str, Any],
        offset_x: int,
        offset_y: int,
    ) -> None:
        text = str(layout.get("footer_text", "DSM PHOTO BOOTH"))
        if not text:
            return
        y = int(layout.get("footer_y", self.canvas_size[1] - 70)) + offset_y
        font_size = int(layout.get("footer_font_size", 32))
        try:
            font = ImageFont.truetype("arialbd.ttf", font_size)
        except OSError:
            font = ImageFont.load_default(size=font_size)
        draw = ImageDraw.Draw(canvas)
        left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
        copy_width = int(layout.get("copy_width", 600))
        draw.text(
            (
                offset_x + (copy_width - (right - left)) / 2,
                y - (bottom - top) / 2,
            ),
            text,
            fill=layout.get("footer_color", "#202020"),
            font=font,
        )

    def _apply_frame(self, canvas: Image.Image) -> None:
        if not self.frame_path.is_file():
            return
        with Image.open(self.frame_path) as frame:
            overlay = frame.convert("RGBA")
            if overlay.size != self.canvas_size:
                overlay = overlay.resize(self.canvas_size, Image.Resampling.LANCZOS)
            canvas.paste(overlay, (0, 0), overlay)
