from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops

from core.config import load_config
from photo.composer import PhotoComposer


def compose_layout(tmp_path: Path, layout_id: str) -> tuple[Path, object]:
    root = Path(__file__).resolve().parents[1]
    config = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    colors = ["#e24b4b", "#4b74e2", "#54ad68", "#e2bb4b"]
    sources = []
    for index, color in enumerate(colors, start=1):
        path = tmp_path / f"source_{index}.jpg"
        Image.new("RGB", (900, 600), color).save(path, quality=100)
        sources.append(path)

    composer = PhotoComposer(
        (config.output_width, config.output_height),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        tmp_path / "missing-frame.png",
    )
    output = composer.compose(sources, tmp_path / f"{layout_id}.jpg", layout_id)
    return output, config


def test_grid_2x2_uses_one_full_4x6_sheet(tmp_path: Path) -> None:
    output, config = compose_layout(tmp_path, "grid_2x2")
    layout = config.layout_for("grid_2x2")

    assert layout["copy_offsets"] == [[0, 0]]
    assert layout["copy_width"] == 1200
    assert layout["photo_slots"] == [
        [52, 82, 530, 730],
        [626, 82, 530, 730],
        [52, 851, 530, 730],
        [626, 851, 530, 730],
    ]
    with Image.open(output) as result:
        assert result.size == (1200, 1800)
        # The upper-left and upper-right cells contain different source photos,
        # proving that the page is one large grid rather than two copied strips.
        left_color = result.getpixel((325, 380))
        right_color = result.getpixel((875, 380))
        assert left_color[0] > left_color[2]
        assert right_color[2] > right_color[0]
        assert ImageChops.difference(
            result.crop((0, 0, 600, 1800)),
            result.crop((600, 0, 1200, 1800)),
        ).getbbox() is not None


def test_vertical_strip_keeps_two_identical_cuttable_copies(tmp_path: Path) -> None:
    output, config = compose_layout(tmp_path, "vertical_strip")
    layout = config.layout_for("vertical_strip")

    assert layout["copy_offsets"] == [[0, 0], [600, 0]]
    assert layout["photo_slots"] == [
        [48, 73, 505, 360],
        [48, 460, 505, 360],
        [48, 847, 505, 360],
        [48, 1234, 505, 360],
    ]
    with Image.open(output) as result:
        assert result.size == (1200, 1800)
        left = result.crop((0, 0, 600, 1800))
        right = result.crop((600, 0, 1200, 1800))
        assert ImageChops.difference(left, right).getbbox() is None
