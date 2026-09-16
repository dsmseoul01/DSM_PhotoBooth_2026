from pathlib import Path

from PIL import Image

from camera.mock_controller import MockCameraController
from core.config import load_config
from core.session import SessionManager
from photo.composer import PhotoComposer


def test_mock_capture_and_compose(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    config = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    session = SessionManager(tmp_path / "sessions").create()
    camera = MockCameraController(tmp_path / "empty_sources", capture_delay_ms=0)
    camera.connect()
    originals = [camera.capture(session.original_path(i)) for i in range(1, 5)]

    composer = PhotoComposer(
        (config.output_width, config.output_height),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        tmp_path / "missing-frame.png",
    )
    result = composer.compose(originals, session.result_path, "grid_2x2")

    assert all(path.is_file() for path in originals)
    assert result.is_file()
    with Image.open(result) as image:
        assert image.size == (1200, 1800)
        assert image.info["dpi"][0] == 300
