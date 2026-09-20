from pathlib import Path

import pytest
from PIL import Image, ImageChops

from core.config import load_config
from photo.composer import PhotoComposer
from photo.filters import (
    BRIGHT_FILTER_BRIGHTNESS,
    BRIGHT_FILTER_COLOR,
    BRIGHT_FILTER_CONTRAST,
    FILTER_BRIGHT,
    FILTER_GRAYSCALE,
    FILTER_NORMAL,
    apply_photo_filter,
)
from workers.compose_worker import ComposeWorker


def _config():
    root = Path(__file__).resolve().parents[1]
    return load_config(root / "config" / "config.json", root, load_operator_settings=False)


def _sources(tmp_path: Path) -> list[Path]:
    paths = []
    for index, color in enumerate(((180, 70, 40), (40, 150, 210), (75, 170, 85), (220, 170, 45))):
        path = tmp_path / f"source_{index}.jpg"
        Image.new("RGB", (900, 600), color).save(path)
        paths.append(path)
    return paths


def _composer(config) -> PhotoComposer:
    return PhotoComposer(
        (config.output_width, config.output_height),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )


def test_bright_filter_constants_are_conservative() -> None:
    assert BRIGHT_FILTER_BRIGHTNESS == pytest.approx(1.06)
    assert BRIGHT_FILTER_CONTRAST == pytest.approx(1.05)
    assert BRIGHT_FILTER_COLOR == pytest.approx(1.08)


def test_filter_returns_new_image_without_mutating_source() -> None:
    source = Image.new("RGBA", (2, 1), (160, 60, 30, 128))
    before = source.copy()
    filtered = apply_photo_filter(source, FILTER_BRIGHT)
    grayscale = apply_photo_filter(source, FILTER_GRAYSCALE)
    try:
        assert ImageChops.difference(source, before).getbbox() is None
        assert filtered is not source
        assert grayscale.getpixel((0, 0))[0] == grayscale.getpixel((0, 0))[1]
        assert grayscale.getpixel((0, 0))[1] == grayscale.getpixel((0, 0))[2]
        assert grayscale.getpixel((0, 0))[3] == 128
    finally:
        source.close()
        before.close()
        filtered.close()
        grayscale.close()


def test_compose_worker_passes_filter_to_final_composition(tmp_path: Path) -> None:
    class RecordingComposer:
        def __init__(self) -> None:
            self.calls = []

        def compose(self, *args):
            self.calls.append(args)
            return args[1]

    composer = RecordingComposer()
    output = tmp_path / "result.jpg"
    worker = ComposeWorker(
        composer, [], output, "grid_2x2", "frame", FILTER_GRAYSCALE
    )
    worker.run()
    assert composer.calls[0][-1] == FILTER_GRAYSCALE


@pytest.mark.parametrize("layout_id", ["grid_2x2", "vertical_strip"])
def test_filters_apply_to_photo_content_before_frame_overlay(
    tmp_path: Path, layout_id: str
) -> None:
    config = _config()
    composer = _composer(config)
    sources = _sources(tmp_path)
    original_source_bytes = sources[0].read_bytes()
    frame_id = str(config.frames_for(layout_id)[0]["id"])
    layout = config.layout_for(layout_id)
    x, y, width, height = layout["photo_slots"][0]
    center = (x + width // 2, y + height // 2)
    normal = composer.render_image(
        sources, layout_id, frame_id, allow_partial=False, filter_id=FILTER_NORMAL
    )
    bright = composer.render_image(
        sources, layout_id, frame_id, allow_partial=False, filter_id=FILTER_BRIGHT
    )
    grayscale = composer.render_image(
        sources, layout_id, frame_id, allow_partial=False, filter_id=FILTER_GRAYSCALE
    )
    try:
        assert bright.getpixel(center) != normal.getpixel(center)
        red, green, blue, _ = grayscale.getpixel(center)
        assert red == green == blue
        with Image.open(config.frame_for(layout_id, frame_id)["path"]) as frame:
            assert bright.getpixel((10, 10)) == frame.getpixel((10, 10))
    finally:
        normal.close()
        bright.close()
        grayscale.close()

    assert sources[0].read_bytes() == original_source_bytes
