from __future__ import annotations

import hashlib
import os
from pathlib import Path

from PIL import Image, ImageDraw

from photo.composer import PhotoComposer


def _build_composer(tmp_path: Path) -> tuple[PhotoComposer, Path, Path]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    source_path = tmp_path / "source.jpg"
    source = Image.new("RGB", (600, 400), "blue")
    draw = ImageDraw.Draw(source)
    draw.rectangle((0, 0, 180, 400), fill="red")
    source.save(source_path, quality=95)
    source.close()

    frame_path = tmp_path / "frame.png"
    Image.new("RGBA", (120, 180), (0, 0, 0, 0)).save(frame_path)
    layouts = {
        "grid_2x2": {
            "background_color": "#ffffff",
            "copy_offsets": [[0, 0]],
            "photo_slots": [[10, 20, 100, 140]],
            "default_frame_id": "frame",
            "frames": [{"id": "frame", "path": frame_path}],
        }
    }
    return (
        PhotoComposer((120, 180), 300, 95, layouts, frame_path, True),
        source_path,
        frame_path,
    )


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_session_preview_cache_is_pixel_identical_and_preserves_source(
    tmp_path: Path, monkeypatch,
) -> None:
    composer, source_path, _ = _build_composer(tmp_path)
    source_digest = _digest(source_path)
    baseline = composer.render_preview(
        [source_path], "grid_2x2", "frame", composer.canvas_size
    )
    try:
        baseline_bytes = baseline.tobytes()
    finally:
        baseline.close()

    real_open = Image.open
    source_open_count = 0

    def tracked_open(path, *args, **kwargs):
        nonlocal source_open_count
        if Path(path).resolve() == source_path.resolve():
            source_open_count += 1
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(Image, "open", tracked_open)
    composer.begin_preview_session("session-1")
    first = composer.render_preview(
        [source_path],
        "grid_2x2",
        "frame",
        composer.canvas_size,
        cache_session_id="session-1",
    )
    second = composer.render_preview(
        [source_path],
        "grid_2x2",
        "frame",
        composer.canvas_size,
        cache_session_id="session-1",
    )
    try:
        assert first.tobytes() == baseline_bytes
        assert second.tobytes() == baseline_bytes
        assert len(composer._preview_source_cache) == 1
        assert source_open_count == 1
    finally:
        first.close()
        second.close()

    composer.begin_preview_session("session-2")
    assert len(composer._preview_source_cache) == 0
    assert _digest(source_path) == source_digest


def test_frame_overlay_cache_invalidates_when_png_changes(tmp_path: Path) -> None:
    composer, source_path, frame_path = _build_composer(tmp_path)
    composer.begin_preview_session("session-1")
    first = composer.render_preview(
        [source_path],
        "grid_2x2",
        "frame",
        composer.canvas_size,
        cache_session_id="session-1",
    )
    try:
        first_pixel = first.getpixel((0, 0))
    finally:
        first.close()

    changed = Image.new("RGBA", (120, 180), (0, 0, 0, 0))
    ImageDraw.Draw(changed).rectangle((0, 0, 15, 15), fill="yellow")
    changed.save(frame_path)
    changed.close()
    stat = frame_path.stat()
    os.utime(frame_path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))

    second = composer.render_preview(
        [source_path],
        "grid_2x2",
        "frame",
        composer.canvas_size,
        cache_session_id="session-1",
    )
    try:
        assert second.getpixel((0, 0)) != first_pixel
        assert second.getpixel((0, 0))[:3] == (255, 255, 0)
    finally:
        second.close()
    matching_entries = [
        key for key in composer._frame_overlay_cache if key[0] == frame_path.resolve()
    ]
    assert len(matching_entries) == 1


def test_final_composition_is_unchanged_after_preview_cache_use(
    tmp_path: Path,
) -> None:
    composer, source_path, _ = _build_composer(tmp_path)
    composer.begin_preview_session("session-1")
    preview = composer.render_preview(
        [source_path],
        "grid_2x2",
        "frame",
        composer.canvas_size,
        filter_id="bright",
        cache_session_id="session-1",
    )
    preview.close()
    cached_output = composer.compose(
        [source_path],
        tmp_path / "cached.jpg",
        "grid_2x2",
        "frame",
        "bright",
    )

    baseline, _, _ = _build_composer(tmp_path / "baseline")
    baseline_source = tmp_path / "baseline" / "source.jpg"
    baseline_output = baseline.compose(
        [baseline_source],
        tmp_path / "baseline.jpg",
        "grid_2x2",
        "frame",
        "bright",
    )
    assert cached_output.read_bytes() == baseline_output.read_bytes()
