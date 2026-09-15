from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageChops

from core.config import load_config
from photo.composer import PhotoComposer


@pytest.mark.parametrize("layout_id", ["grid_2x2", "vertical_strip"])
def test_each_layout_creates_two_identical_cuttable_copies(
    tmp_path: Path, layout_id: str
) -> None:
    root = Path(__file__).resolve().parents[1]
    config = load_config(root / "config" / "config.json", root)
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

    with Image.open(output) as result:
        assert result.size == (1200, 1800)
        left = result.crop((0, 0, 600, 1800))
        right = result.crop((600, 0, 1200, 1800))
        assert ImageChops.difference(left, right).getbbox() is None
