from dataclasses import replace
from pathlib import Path

from PIL import Image

from camera.mock_controller import MockCameraController
from core.config import load_config
from core.session import SessionManager
from photo.composer import PhotoComposer
from workers.capture_worker import CaptureWorker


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


def test_first_capture_uses_separate_countdown(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    base = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    config = replace(
        base,
        first_countdown_seconds=2,
        countdown_seconds=1,
        countdown_interval_ms=1,
        capture_count=2,
    )
    session = SessionManager(tmp_path / "sessions").create()
    camera = MockCameraController(tmp_path / "empty_sources", capture_delay_ms=0)
    composer = PhotoComposer(
        (config.output_width, config.output_height),
        config.output_dpi,
        config.jpeg_quality,
        config.layouts,
        config.frame_path,
    )
    worker = CaptureWorker(config, camera, composer, session, "grid_2x2")
    countdown_events: list[tuple[int, int, int]] = []
    worker.countdown_changed.connect(
        lambda remaining, current, total: countdown_events.append(
            (remaining, current, total)
        )
    )

    worker.run()

    assert countdown_events == [
        (2, 1, 2),
        (1, 1, 2),
        (0, 1, 2),
        (1, 2, 2),
        (0, 2, 2),
    ]
