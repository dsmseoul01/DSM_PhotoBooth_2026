from pathlib import Path

from PIL import Image, ImageChops

from core.config import load_config
from core.frame_catalog import MIN_TRANSPARENT_SLOT_RATIO
from photo.composer import PhotoComposer


def project_config():
    root = Path(__file__).resolve().parents[1]
    return load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )


def make_sources(tmp_path: Path) -> list[Path]:
    sources: list[Path] = []
    for index, color in enumerate(("#e23b3b", "#356ee2", "#42a95b", "#dfb932")):
        path = tmp_path / f"source_{index}.png"
        Image.new("RGB", (900, 600), color).save(path)
        sources.append(path)
    return sources


def test_all_frame_png_files_are_rgba_with_sufficiently_visible_photo_slots() -> None:
    config = project_config()
    for layout_id in ("grid_2x2", "vertical_strip"):
        layout = config.layout_for(layout_id)
        for frame in config.frames_for(layout_id):
            with Image.open(frame["path"]) as image:
                assert image.size == (1200, 1800)
                assert image.mode == "RGBA"
                alpha = image.getchannel("A")
                for offset_x, offset_y in layout["copy_offsets"]:
                    for x, y, width, height in layout["photo_slots"]:
                        slot_alpha = alpha.crop(
                            (
                                x + offset_x,
                                y + offset_y,
                                x + offset_x + width,
                                y + offset_y + height,
                            )
                        )
                        transparent_pixels = slot_alpha.histogram()[0]
                        total_pixels = slot_alpha.width * slot_alpha.height
                        assert transparent_pixels / total_pixels >= (
                            MIN_TRANSPARENT_SLOT_RATIO
                        )


def test_all_frames_place_photos_in_configured_slots(tmp_path: Path) -> None:
    config = project_config()
    composer = PhotoComposer(
        (1200, 1800),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )
    sources = make_sources(tmp_path)
    expected_colors = (
        (226, 59, 59),
        (53, 110, 226),
        (66, 169, 91),
        (223, 185, 50),
    )

    for layout_id in ("grid_2x2", "vertical_strip"):
        layout = config.layout_for(layout_id)
        for frame in config.frames_for(layout_id):
            rendered = composer.render_image(
                sources, layout_id, frame["id"], allow_partial=False
            )
            try:
                assert rendered.size == (1200, 1800)
                for offset_x, offset_y in layout["copy_offsets"]:
                    for index, (x, y, width, height) in enumerate(layout["photo_slots"]):
                        center = (
                            x + offset_x + width // 2,
                            y + offset_y + height // 2,
                        )
                        assert rendered.getpixel(center)[:3] == expected_colors[index]
            finally:
                rendered.close()


def test_frame_overlay_is_applied_after_photos(tmp_path: Path) -> None:
    config = project_config()
    composer = PhotoComposer(
        (1200, 1800),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )
    sources = make_sources(tmp_path)
    frame_id = str(config.frames_for("grid_2x2")[0]["id"])
    frame_path = config.frame_for("grid_2x2", frame_id)["path"]

    rendered = composer.render_image(
        sources, "grid_2x2", frame_id, allow_partial=False
    )
    try:
        with Image.open(frame_path) as frame:
            assert rendered.getpixel((10, 10)) == frame.getpixel((10, 10))
        assert rendered.getpixel((300, 400))[:3] == (226, 59, 59)
    finally:
        rendered.close()


def test_configured_slot_includes_last_pixel(
    tmp_path: Path,
) -> None:
    config = project_config()
    composer = PhotoComposer(
        (1200, 1800),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )
    sources = make_sources(tmp_path)

    rendered = composer.render_image(
        sources, "grid_2x2", config.default_frame_id_for("grid_2x2"),
        allow_partial=False,
    )
    try:
        # x=579 is the final pixel in the requested first slot (x=60, w=520).
        assert rendered.getpixel((579, 100))[:3] == (226, 59, 59)
    finally:
        rendered.close()


def test_full_preview_and_final_render_use_identical_pipeline(tmp_path: Path) -> None:
    config = project_config()
    composer = PhotoComposer(
        (1200, 1800),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )
    sources = make_sources(tmp_path)
    frame_id = str(config.frames_for("vertical_strip")[-1]["id"])

    final_render = composer.render_image(
        sources, "vertical_strip", frame_id, allow_partial=False
    )
    preview = composer.render_preview(
        sources, "vertical_strip", frame_id, preview_size=(1200, 1800)
    )
    try:
        assert ImageChops.difference(final_render, preview).getbbox() is None
    finally:
        final_render.close()
        preview.close()


def test_neutral_selection_preview_uses_slots_without_decoration(tmp_path: Path) -> None:
    config = project_config()
    composer = PhotoComposer(
        (1200, 1800),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )
    sources = make_sources(tmp_path)

    preview = composer.render_neutral_preview(
        sources[:2], "grid_2x2", preview_size=(1200, 1800)
    )
    try:
        assert preview.getpixel((300, 400))[:3] == (226, 59, 59)
        assert preview.getpixel((850, 400))[:3] == (53, 110, 226)
        assert preview.getpixel((20, 20))[:3] == (63, 63, 63)
    finally:
        preview.close()


def test_vertical_selection_preview_shows_two_copies_and_cut_guide(
    tmp_path: Path,
) -> None:
    config = project_config()
    composer = PhotoComposer(
        (1200, 1800),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )
    sources = make_sources(tmp_path)

    preview = composer.render_neutral_preview(
        sources, "vertical_strip", preview_size=(1200, 1800)
    )
    try:
        assert preview.getpixel((300, 250))[:3] == (226, 59, 59)
        assert preview.getpixel((900, 250))[:3] == (226, 59, 59)
        assert preview.getpixel((600, 100))[:3] == (208, 208, 208)
    finally:
        preview.close()
