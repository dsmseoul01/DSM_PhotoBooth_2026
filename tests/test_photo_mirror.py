from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from PySide6.QtWidgets import QApplication

from core.config import load_config
from core.photo_uploader import HttpPhotoUploader
from photo.composer import PhotoComposer
from printer.mock_controller import MockPrinterController
from test_gui_workflow import close_test_window, fast_config
from ui.main_window import MainWindow


def asymmetric_original(path: Path) -> bytes:
    image = Image.new("RGB", (900, 600), "red")
    ImageDraw.Draw(image).rectangle((450, 0, 899, 599), fill="blue")
    image.save(path, "JPEG", quality=100, subsampling=0)
    image.close()
    return path.read_bytes()


@pytest.mark.parametrize("mirror", [False, True])
def test_live_view_selection_and_composer_share_one_mirror_setting(
    tmp_path: Path, mirror: bool,
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(replace(fast_config(tmp_path), live_view_mirror=mirror))
    assert window.shooting_page.preview.live_view_mirror is mirror
    assert window.photo_selection_page.mirror_photos is mirror
    assert window._composer.mirror_photos is mirror
    close_test_window(window)


def marked_composer(tmp_path: Path, layout_id: str) -> tuple[PhotoComposer, dict]:
    root = Path(__file__).resolve().parents[1]
    config = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    layout = deepcopy(config.layout_for(layout_id))
    frame_path = tmp_path / "marker.png"
    frame = Image.new("RGBA", (1200, 1800), (0, 0, 0, 0))
    draw = ImageDraw.Draw(frame)
    draw.rectangle((0, 0, 29, 29), fill="red")
    draw.rectangle((1170, 0, 1199, 29), fill="blue")
    frame.save(frame_path)
    frame.close()
    layout["frames"] = [{"id": "marker", "path": frame_path}]
    layout["default_frame_id"] = "marker"
    return PhotoComposer(
        (1200, 1800), 300, 100, {layout_id: layout}, frame_path,
        mirror_photos=True,
    ), layout


@pytest.mark.parametrize("layout_id", ["grid_2x2", "vertical_strip"])
def test_only_photo_content_is_mirrored_in_result_and_original_is_unchanged(
    tmp_path: Path, layout_id: str,
) -> None:
    original = tmp_path / "original_01.jpg"
    original_bytes = asymmetric_original(original)
    composer, layout = marked_composer(tmp_path, layout_id)
    sources = [original] * 4

    rendered = composer.render_image(
        sources, layout_id, "marker", allow_partial=False
    )
    try:
        assert rendered.size == (1200, 1800)
        # Asymmetric frame marks stay on their original sides.
        assert rendered.getpixel((10, 10)) == (255, 0, 0, 255)
        assert rendered.getpixel((1190, 10)) == (0, 0, 255, 255)
        for offset_x, offset_y in layout["copy_offsets"]:
            for x, y, width, height in layout["photo_slots"]:
                left = rendered.getpixel((x + offset_x + width // 10, y + offset_y + height // 2))
                right = rendered.getpixel((x + offset_x + width * 9 // 10, y + offset_y + height // 2))
                assert left[2] > left[0]  # original right/blue is now on the left
                assert right[0] > right[2]  # original left/red is now on the right
    finally:
        rendered.close()

    result_path = tmp_path / "result.jpg"
    composer.compose(sources, result_path, layout_id, "marker")
    with Image.open(result_path) as result:
        assert result.size == (1200, 1800)
        assert result.getpixel((10, 10))[0] > result.getpixel((10, 10))[2]
        assert result.getpixel((1190, 10))[2] > result.getpixel((1190, 10))[0]
        x, y, width, height = layout["photo_slots"][0]
        left = result.getpixel((x + width // 10, y + height // 2))
        right = result.getpixel((x + width * 9 // 10, y + height // 2))
        assert left[2] > left[0]
        assert right[0] > right[2]
    assert original.read_bytes() == original_bytes


def test_print_and_qr_upload_use_mirrored_result_without_another_flip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = tmp_path / "original_01.jpg"
    original_bytes = asymmetric_original(original)
    composer, _ = marked_composer(tmp_path, "grid_2x2")
    result_path = tmp_path / "result.jpg"
    composer.compose([original] * 4, result_path, "grid_2x2", "marker")
    result_bytes = result_path.read_bytes()

    printer = MockPrinterController(print_delay_ms=0)
    printer.connect()
    printer.print_image(result_path)
    assert printer.last_printed_path == result_path

    request_data = []

    class Response:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return json.dumps({
                "download_url": "https://example.invalid/download",
                "expires_at": "2030-01-01T00:00:00Z",
                "object_id": "mock-id",
            }).encode()

    def fake_open(request, timeout):
        request_data.append(request.data)
        return Response()

    monkeypatch.setattr("core.photo_uploader.urlopen", fake_open)
    HttpPhotoUploader("https://example.invalid/upload", "test-key").upload(result_path)
    assert request_data == [result_bytes]
    assert result_path.read_bytes() == result_bytes
    assert original.read_bytes() == original_bytes
