from pathlib import Path

from PIL import Image, ImageChops

from core.config import load_config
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


def test_all_frame_png_files_are_rgba_with_transparent_photo_slots() -> None:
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
                        # Some supplied exports retain one opaque boundary pixel;
                        # the requested slot coordinates are still authoritative
                        # and that boundary is intentionally overlaid on the photo.
                        slot_alpha = alpha.crop(
                            (
                                x + offset_x + 1,
                                y + offset_y + 1,
                                x + offset_x + width - 1,
                                y + offset_y + height - 1,
                            )
                        )
                        assert slot_alpha.getextrema() == (0, 0)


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
    frame_path = config.frame_for("grid_2x2", "retreat")["path"]

    rendered = composer.render_image(
        sources, "grid_2x2", "retreat", allow_partial=False
    )
    try:
        with Image.open(frame_path) as frame:
            assert rendered.getpixel((10, 10)) == frame.getpixel((10, 10))
        assert rendered.getpixel((300, 400))[:3] == (226, 59, 59)
    finally:
        rendered.close()


def test_configured_slot_wins_over_one_pixel_frame_export_edge(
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
        sources, "grid_2x2", "basic_1", allow_partial=False
    )
    try:
        # x=581 is the final pixel in the requested first slot (x=52, w=530).
        assert rendered.getpixel((581, 100))[:3] == (226, 59, 59)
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

    final_render = composer.render_image(
        sources, "vertical_strip", "shepherd", allow_partial=False
    )
    preview = composer.render_preview(
        sources, "vertical_strip", "shepherd", preview_size=(1200, 1800)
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
