import json
from pathlib import Path

from core.config import load_config


def test_default_project_config_loads() -> None:
    root = Path(__file__).resolve().parents[1]
    config = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    assert config.countdown_seconds == 8
    assert config.countdown_start == 8
    assert config.photo_count == 4
    assert config.capture_count == 4
    assert config.max_print_copies == 3
    assert config.output_width == 1200
    assert config.output_height == 1800
    assert config.mock_camera is True
    assert config.camera_mode == "mock"
    assert config.printer_mode == "mock"
    assert config.default_layout_id == "grid_2x2"
    assert set(config.layouts) == {"grid_2x2", "vertical_strip"}


def test_legacy_countdown_camera_and_layout_keys_still_load(tmp_path: Path) -> None:
    legacy_config = {
        "countdown_start": 5,
        "photo_count": 4,
        "mock_camera": True,
        "output_width": 1200,
        "output_height": 1800,
        "layout": {
            "photo_slots": [
                [10, 10, 100, 100],
                [10, 120, 100, 100],
                [10, 230, 100, 100],
                [10, 340, 100, 100],
            ]
        },
    }
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(legacy_config), encoding="utf-8")

    config = load_config(path, tmp_path, load_operator_settings=False)

    assert config.countdown_seconds == 5
    assert config.camera_mode == "mock"
    assert config.default_layout_id == "vertical_strip"
