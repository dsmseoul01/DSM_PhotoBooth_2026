from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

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
        [60, 80, 520, 720],
        [620, 80, 520, 720],
        [60, 840, 520, 720],
        [620, 840, 520, 720],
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
        [50, 60, 500, 350],
        [50, 440, 500, 350],
        [50, 820, 500, 350],
        [50, 1200, 500, 350],
    ]
    with Image.open(output) as result:
        assert result.size == (1200, 1800)
        left = result.crop((0, 0, 600, 1800))
        right = result.crop((600, 0, 1200, 1800))
        assert ImageChops.difference(left, right).getbbox() is None


def test_result_jpeg_keeps_source_left_right_orientation(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    config = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    source = tmp_path / "asymmetric.png"
    photo = Image.new("RGB", (900, 600), "red")
    ImageDraw.Draw(photo).rectangle((450, 0, 899, 599), fill="blue")
    photo.save(source)
    photo.close()
    composer = PhotoComposer(
        (1200, 1800),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )
    for layout_id in ("grid_2x2", "vertical_strip"):
        output = composer.compose(
            [source] * 4, tmp_path / f"{layout_id}_orientation.jpg", layout_id
        )
        x, y, width, height = config.layout_for(layout_id)["photo_slots"][0]
        with Image.open(output) as result:
            left = result.getpixel((x + width // 8, y + height // 2))
            right = result.getpixel((x + width * 7 // 8, y + height // 2))
            assert left[0] > left[2]
            assert right[2] > right[0]


def test_frame_specific_slots_are_used_for_final_composition(tmp_path: Path) -> None:
    frame_path = tmp_path / "custom.png"
    Image.new("RGBA", (400, 400), (0, 0, 0, 0)).save(frame_path)
    default_slots = [
        [10, 10, 80, 100], [100, 10, 80, 100],
        [10, 120, 80, 100], [100, 120, 80, 100],
    ]
    custom_slots = [
        [210, 10, 80, 100], [300, 10, 80, 100],
        [210, 120, 80, 100], [300, 120, 80, 100],
    ]
    layout = {
        "photo_slots": default_slots,
        "copy_offsets": [[0, 0]],
        "default_frame_id": "custom",
        "frames": [{
            "id": "custom", "path": frame_path, "photo_slots": custom_slots
        }],
    }
    source = tmp_path / "red.jpg"
    Image.new("RGB", (800, 1000), "red").save(source)
    composer = PhotoComposer((400, 400), 300, 95, {"grid": layout}, tmp_path / "none")

    output = composer.compose([source] * 4, tmp_path / "result.jpg", "grid", "custom")

    with Image.open(output) as result:
        custom_pixel = result.getpixel((250, 50))
        default_pixel = result.getpixel((50, 50))
        assert custom_pixel[0] > 200 and custom_pixel[1] < 40
        assert all(channel > 240 for channel in default_pixel)
