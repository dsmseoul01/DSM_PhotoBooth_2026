from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtWidgets import QApplication

from core.config import load_config
from photo.composer import PhotoComposer
from ui.photo_selection_page import PhotoSelectionPage


@pytest.mark.parametrize(
    ("layout_id", "slot_size"),
    [("grid_2x2", (520, 720)), ("vertical_strip", (500, 350))],
)
@pytest.mark.parametrize("mirror_photos", [False, True])
def test_choice_thumbnail_matches_final_slot_center_crop(
    tmp_path: Path, layout_id: str, slot_size: tuple[int, int],
    mirror_photos: bool,
) -> None:
    app = QApplication.instance() or QApplication([])
    root = Path(__file__).resolve().parents[1]
    config = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    layout = config.layout_for(layout_id)
    source_path = tmp_path / "asymmetric.png"
    source = Image.new("RGB", (900, 600), "#54a64f")
    draw = ImageDraw.Draw(source)
    draw.rectangle((0, 0, 299, 599), fill="#d94c4c")
    draw.rectangle((600, 0, 899, 599), fill="#444cdb")
    source.save(source_path)
    source.close()
    original_bytes = source_path.read_bytes()

    page = PhotoSelectionPage(mirror_photos=mirror_photos)
    page.set_preview_layout(
        layout["photo_slots"], layout["copy_offsets"], (1200, 1800)
    )
    page.set_photos([source_path] * 4)
    page.resize(1100, 800)
    page.show()
    app.processEvents()
    card = page.cards[0]
    assert (card._source_pixmap.width(), card._source_pixmap.height()) == slot_size
    displayed = card.thumbnail.pixmap()
    assert displayed is not None
    assert abs(displayed.width() / displayed.height() -
               slot_size[0] / slot_size[1]) < 0.01

    data = QByteArray()
    buffer = QBuffer(data)
    assert buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert card._source_pixmap.save(buffer, "PNG")
    buffer.close()
    with Image.open(BytesIO(bytes(data))) as thumbnail:
        composer = PhotoComposer(
            (1200, 1800),
            config.output_dpi,
            config.jpeg_quality,
            config.layouts,
            config.frame_path,
            mirror_photos=mirror_photos,
        )
        result = composer.render_neutral_preview(
            [source_path] * 4, layout_id, preview_size=(1200, 1800)
        )
        try:
            x, y, width, height = layout["photo_slots"][0]
            slot = result.crop((x, y, x + width, y + height)).convert("RGB")
            try:
                # The neutral preview draws a one-pixel slot outline.
                interior = (1, 1, width - 1, height - 1)
                assert ImageChops.difference(
                    thumbnail.convert("RGB").crop(interior),
                    slot.crop(interior),
                ).getbbox() is None
                left = thumbnail.getpixel((2, height // 2))[:3]
                right = thumbnail.getpixel((width - 3, height // 2))[:3]
                assert (left[2] > left[0]) is mirror_photos
                assert (right[0] > right[2]) is mirror_photos
            finally:
                slot.close()
        finally:
            result.close()
    assert source_path.read_bytes() == original_bytes
    page.close()
