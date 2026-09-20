from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

from photo.crop import fit_photo_to_slot


class CompositionError(RuntimeError):
    pass


class PhotoComposer:
    """Uses one layout/crop/overlay pipeline for previews and final JPEGs."""

    def __init__(
        self,
        canvas_size: tuple[int, int],
        dpi: int,
        jpeg_quality: int,
        layouts: dict[str, dict[str, Any]] | dict[str, Any],
        frame_path: Path,
        mirror_photos: bool = False,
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
        self.mirror_photos = mirror_photos
        self._logger = logging.getLogger("dsm_photo_booth")

    def compose(
        self,
        source_paths: list[Path],
        output_path: Path,
        layout_id: str | None = None,
        frame_id: str | None = None,
    ) -> Path:
        selected_layout_id, _ = self._layout(layout_id)
        canvas = self.render_image(
            source_paths,
            selected_layout_id,
            frame_id,
            allow_partial=False,
        )
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = output_path.with_suffix(".jpg.part")
            rgb_canvas = canvas.convert("RGB")
            try:
                rgb_canvas.save(
                    temporary_path,
                    "JPEG",
                    quality=self.jpeg_quality,
                    dpi=(self.dpi, self.dpi),
                    subsampling=0,
                )
            finally:
                rgb_canvas.close()
            temporary_path.replace(output_path)
            self._logger.info(
                "이미지 합성 성공: layout=%s, frame=%s, path=%s",
                selected_layout_id,
                frame_id or self.default_frame_id(selected_layout_id),
                output_path,
            )
            return output_path
        except CompositionError:
            raise
        except Exception as exc:
            self._logger.exception("이미지 합성 저장 실패")
            raise CompositionError(f"이미지 합성에 실패했습니다: {exc}") from exc
        finally:
            canvas.close()

    def render_preview(
        self,
        source_paths: list[Path],
        layout_id: str,
        frame_id: str,
        preview_size: tuple[int, int] = (360, 540),
    ) -> Image.Image:
        """Returns a preview rendered by the same path as the final JPEG."""
        return self.render_image(
            source_paths,
            layout_id,
            frame_id,
            allow_partial=True,
            target_size=preview_size,
        )

    def render_neutral_preview(
        self,
        source_paths: list[Path],
        layout_id: str,
        preview_size: tuple[int, int] = (360, 540),
    ) -> Image.Image:
        """Render the selected layout without implying a decorative frame choice."""
        return self.render_image(
            source_paths,
            layout_id,
            None,
            allow_partial=True,
            target_size=preview_size,
            apply_decorative_frame=False,
        )

    def render_image(
        self,
        source_paths: list[Path],
        layout_id: str,
        frame_id: str | None,
        *,
        allow_partial: bool,
        target_size: tuple[int, int] | None = None,
        apply_decorative_frame: bool = True,
    ) -> Image.Image:
        _, layout = self._layout(layout_id)
        slots = self._slots(layout)
        if len(source_paths) > len(slots) or (
            not allow_partial and len(source_paths) != len(slots)
        ):
            raise CompositionError(
                f"사진 {len(slots)}장이 필요하지만 {len(source_paths)}장이 전달되었습니다."
            )

        render_size = target_size or self.canvas_size
        if render_size[0] < 1 or render_size[1] < 1:
            raise CompositionError("미리보기 크기가 올바르지 않습니다.")
        background = "#3f3f3f" if allow_partial else layout.get(
            "background_color", "#ffffff"
        )
        canvas = Image.new("RGBA", render_size, background)
        prepared_sources: list[Image.Image] = []
        try:
            preview_decode_size = (
                (render_size[0] * 2, render_size[1] * 2)
                if render_size != self.canvas_size
                else None
            )
            prepared_sources = self._load_sources(
                source_paths, preview_decode_size
            )
            scale_x = render_size[0] / self.canvas_size[0]
            scale_y = render_size[1] / self.canvas_size[1]
            for offset_x, offset_y in self._copy_offsets(layout):
                for index, rectangle in enumerate(slots):
                    if index >= len(prepared_sources):
                        continue
                    x, y, width, height = rectangle
                    target_width = max(1, round(width * scale_x))
                    target_height = max(1, round(height * scale_y))
                    fitted = fit_photo_to_slot(
                        prepared_sources[index], (target_width, target_height),
                        mirror=self.mirror_photos,
                    ).convert("RGBA")
                    canvas.alpha_composite(
                        fitted,
                        (
                            round((x + offset_x) * scale_x),
                            round((y + offset_y) * scale_y),
                        ),
                    )
                    fitted.close()

            frame_applied = False
            if apply_decorative_frame:
                frame_applied = self._apply_frame(
                    canvas, layout, frame_id, render_size
                )
            else:
                self._draw_neutral_layout(canvas, layout, render_size)
            if not frame_applied and render_size == self.canvas_size:
                for offset_x, offset_y in self._copy_offsets(layout):
                    self._draw_footer(canvas, layout, offset_x, offset_y)
            return canvas
        except CompositionError:
            canvas.close()
            raise
        except Exception as exc:
            canvas.close()
            self._logger.exception("이미지 렌더링 실패")
            raise CompositionError(f"이미지 합성에 실패했습니다: {exc}") from exc
        finally:
            for source in prepared_sources:
                source.close()

    def _draw_neutral_layout(
        self,
        canvas: Image.Image,
        layout: dict[str, Any],
        render_size: tuple[int, int],
    ) -> None:
        """Draw subtle slot boundaries using the exact configured layout geometry."""
        scale_x = render_size[0] / self.canvas_size[0]
        scale_y = render_size[1] / self.canvas_size[1]
        draw = ImageDraw.Draw(canvas)
        for offset_x, offset_y in self._copy_offsets(layout):
            for x, y, width, height in self._slots(layout):
                rectangle = (
                    round((x + offset_x) * scale_x),
                    round((y + offset_y) * scale_y),
                    round((x + offset_x + width) * scale_x) - 1,
                    round((y + offset_y + height) * scale_y) - 1,
                )
                draw.rectangle(rectangle, outline="#b3b3b3", width=1)
        offsets = self._copy_offsets(layout)
        if len(offsets) == 2:
            self._draw_cut_guide(draw, render_size)

    def _draw_cut_guide(
        self, draw: ImageDraw.ImageDraw, render_size: tuple[int, int]
    ) -> None:
        """Draw a preview-only cut guide; final result rendering never calls this."""
        center_x = render_size[0] // 2
        scale = render_size[0] / self.canvas_size[0]
        line_width = max(1, round(3 * scale))
        dash = max(3, round(18 * scale))
        gap = max(3, round(14 * scale))
        start_y = max(18, round(85 * render_size[1] / self.canvas_size[1]))
        for y in range(start_y, render_size[1] - gap, dash + gap):
            draw.line(
                (center_x, y, center_x, min(y + dash, render_size[1] - gap)),
                fill="#d0d0d0",
                width=line_width,
            )

        # Small vector scissors at the top keeps the guide font-independent.
        icon_scale = max(0.45, render_size[0] / 600)
        radius = max(2, round(7 * icon_scale))
        handle_y = max(radius + 2, start_y - round(25 * icon_scale))
        left_x = center_x - radius - 1
        right_x = center_x + radius + 1
        for x in (left_x, right_x):
            draw.ellipse(
                (x - radius, handle_y - radius, x + radius, handle_y + radius),
                outline="#d0d0d0",
                width=line_width,
            )
        blade_y = handle_y + radius
        draw.line(
            (left_x + radius, blade_y, center_x, start_y),
            fill="#d0d0d0",
            width=line_width,
        )
        draw.line(
            (right_x - radius, blade_y, center_x, start_y),
            fill="#d0d0d0",
            width=line_width,
        )

    def layout_display_name(self, layout_id: str) -> str:
        _, layout = self._layout(layout_id)
        return str(layout.get("display_name", layout_id))

    def frame_display_name(self, layout_id: str, frame_id: str) -> str:
        frame = self._frame_definition(self._layout(layout_id)[1], frame_id)
        return str(frame.get("display_name", frame_id)) if frame else frame_id

    def default_frame_id(self, layout_id: str) -> str:
        _, layout = self._layout(layout_id)
        return str(layout.get("default_frame_id", ""))

    def _layout(self, layout_id: str | None) -> tuple[str, dict[str, Any]]:
        selected_id = layout_id or next(iter(self.layouts), "")
        try:
            return selected_id, self.layouts[selected_id]
        except KeyError as exc:
            raise CompositionError(f"지원하지 않는 레이아웃입니다: {selected_id}") from exc

    def _load_sources(
        self,
        source_paths: list[Path],
        preview_decode_size: tuple[int, int] | None = None,
    ) -> list[Image.Image]:
        loaded: list[Image.Image] = []
        try:
            for source_path in source_paths:
                if not source_path.is_file():
                    raise CompositionError(f"원본 사진이 없습니다: {source_path}")
                with Image.open(source_path) as source:
                    if preview_decode_size:
                        source.draft("RGB", preview_decode_size)
                    prepared = ImageOps.exif_transpose(source).convert("RGB")
                    if preview_decode_size:
                        prepared.thumbnail(
                            preview_decode_size, Image.Resampling.LANCZOS
                        )
                    loaded.append(prepared)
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
                raise CompositionError(
                    "photo_slots의 각 항목은 [x, y, width, height]여야 합니다."
                )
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

    def _frame_definition(
        self, layout: dict[str, Any], frame_id: str | None
    ) -> dict[str, Any] | None:
        frames = list(layout.get("frames", []))
        if not frames:
            return None
        selected_id = frame_id or str(layout.get("default_frame_id", ""))
        for frame in frames:
            if str(frame.get("id")) == selected_id:
                return frame
        raise CompositionError(f"지원하지 않는 프레임입니다: {selected_id}")

    def _apply_frame(
        self,
        canvas: Image.Image,
        layout: dict[str, Any],
        frame_id: str | None,
        render_size: tuple[int, int],
    ) -> bool:
        definition = self._frame_definition(layout, frame_id)
        path = Path(definition["path"]) if definition else self.frame_path
        if not path.is_file():
            if definition:
                raise CompositionError(f"프레임 PNG가 없습니다: {path}")
            return False
        with Image.open(path) as source_frame:
            if definition and source_frame.size != self.canvas_size:
                raise CompositionError(
                    f"프레임 PNG 크기는 {self.canvas_size[0]}×{self.canvas_size[1]}px여야 합니다."
                )
            if definition and source_frame.mode != "RGBA":
                raise CompositionError("프레임 PNG는 RGBA 형식이어야 합니다.")
            overlay = source_frame.convert("RGBA")
            try:
                # Treat config slots as authoritative. This also normalizes a
                # one-pixel export rounding edge found in some supplied PNGs.
                alpha = overlay.getchannel("A")
                for offset_x, offset_y in self._copy_offsets(layout):
                    for x, y, width, height in self._slots(layout):
                        alpha.paste(
                            0,
                            (
                                x + offset_x,
                                y + offset_y,
                                x + offset_x + width,
                                y + offset_y + height,
                            ),
                        )
                overlay.putalpha(alpha)
                alpha.close()
                if overlay.size != render_size:
                    resized = overlay.resize(render_size, Image.Resampling.LANCZOS)
                    overlay.close()
                    overlay = resized
                canvas.alpha_composite(overlay)
            finally:
                overlay.close()
        return True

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
