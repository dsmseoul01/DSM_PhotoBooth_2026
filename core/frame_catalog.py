from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image


def discover_frames(
    directory: Path,
    configured_frames: list[dict[str, Any]],
    canvas_size: tuple[int, int],
    photo_slots: list[list[int]],
    copy_offsets: list[list[int]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Return valid PNG frames, preserving configured names/order when possible."""
    warnings: list[str] = []
    if not directory.is_dir():
        return [], [f"프레임 폴더가 없습니다: {directory}"]

    configured_by_path: dict[Path, dict[str, Any]] = {}
    configured_order: dict[Path, int] = {}
    for index, raw in enumerate(configured_frames):
        path = Path(raw.get("path", "")).resolve()
        configured_by_path[path] = raw
        configured_order[path] = index

    try:
        candidates = sorted(
            (
                path
                for path in directory.iterdir()
                if path.is_file() and path.suffix.lower() == ".png"
            ),
            key=lambda path: (
                configured_order.get(path.resolve(), len(configured_order)),
                path.name.casefold(),
            ),
        )
    except OSError as exc:
        return [], [f"프레임 폴더를 읽을 수 없습니다 ({type(exc).__name__}): {directory}"]
    frames: list[dict[str, Any]] = []
    frame_ids: set[str] = set()
    for path in candidates:
        problem = _validate_frame(
            path, canvas_size, photo_slots, copy_offsets
        )
        if problem:
            warnings.append(f"프레임 건너뜀 ({path.name}): {problem}")
            continue
        configured = configured_by_path.get(path.resolve(), {})
        frame_id = str(configured.get("id", path.stem)).strip() or path.stem
        if frame_id in frame_ids:
            warnings.append(f"프레임 건너뜀 ({path.name}): id 중복 ({frame_id})")
            continue
        frame_ids.add(frame_id)
        frames.append(
            {
                "id": frame_id,
                "display_name": str(
                    configured.get("display_name", path.stem.replace("_", " "))
                ),
                "path": path.resolve(),
            }
        )
    return frames, warnings


def _validate_frame(
    path: Path,
    canvas_size: tuple[int, int],
    photo_slots: list[list[int]],
    copy_offsets: list[list[int]],
) -> str | None:
    try:
        with Image.open(path) as image:
            image.load()
            if image.format != "PNG":
                return "PNG 파일이 아닙니다"
            if image.size != canvas_size:
                return f"크기가 {canvas_size[0]}×{canvas_size[1]}px가 아닙니다"
            if image.mode != "RGBA":
                return "RGBA 형식이 아닙니다"
            alpha = image.getchannel("A")
            try:
                for offset_x, offset_y in copy_offsets:
                    for x, y, width, height in photo_slots:
                        inset = 1 if width > 2 and height > 2 else 0
                        region = alpha.crop(
                            (
                                x + offset_x + inset,
                                y + offset_y + inset,
                                x + offset_x + width - inset,
                                y + offset_y + height - inset,
                            )
                        )
                        if region.getextrema() != (0, 0):
                            return "사진 영역이 완전히 투명하지 않습니다"
            finally:
                alpha.close()
    except Exception as exc:
        return f"파일을 읽을 수 없습니다 ({type(exc).__name__})"
    return None
