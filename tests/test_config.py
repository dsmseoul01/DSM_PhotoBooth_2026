import json
from pathlib import Path

from core.config import load_config


def test_default_project_config_loads() -> None:
    root = Path(__file__).resolve().parents[1]
    raw = json.loads((root / "config" / "config.json").read_text(encoding="utf-8"))
    config = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    assert config.first_countdown_seconds == 10
    assert config.countdown_seconds == 8
    assert config.countdown_start == 8
    assert not config.hide_mouse_cursor
    assert not config.kiosk_fullscreen
    assert config.photo_count == 4
    assert config.capture_count == 4
    assert config.max_print_copies == 3
    assert config.output_width == 1200
    assert config.output_height == 1800
    assert config.camera_mode == raw["camera_mode"]
    assert config.live_view_enabled is raw["live_view_enabled"]
    assert config.mock_camera is (raw["camera_mode"] == "mock")
    assert config.printer_mode == "mock"
    assert config.camera_preflight_timeout_seconds == 20
    assert config.printer_name == "Canon SELPHY CP1500"
    assert config.default_layout_id == "grid_2x2"
    assert set(config.layouts) == {"grid_2x2", "vertical_strip"}
    assert config.layout_for("grid_2x2")["photo_slots"] == [
        [52, 82, 530, 730],
        [626, 82, 530, 730],
        [52, 851, 530, 730],
        [626, 851, 530, 730],
    ]
    assert config.layout_for("vertical_strip")["photo_slots"] == [
        [48, 73, 505, 360],
        [48, 460, 505, 360],
        [48, 847, 505, 360],
        [48, 1234, 505, 360],
    ]
    for layout_id in config.layouts:
        frames = config.frames_for(layout_id)
        assert [frame["id"] for frame in frames] == [
            "basic_1",
            "basic_2",
            "retreat",
            "shepherd",
        ]
        assert all(frame["path"].is_file() for frame in frames)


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
    assert config.first_countdown_seconds == 5
    assert config.camera_mode == "mock"
    assert config.live_view_enabled is False
    assert config.default_layout_id == "vertical_strip"
