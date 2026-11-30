import json
from pathlib import Path

import pytest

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
    assert config.live_view_mirror is raw["live_view_mirror"]
    assert config.mock_camera is (raw["camera_mode"] == "mock")
    assert config.printer_mode == raw.get("printer_mode", "mock")
    assert config.camera_preflight_timeout_seconds == 20
    assert config.printer_name == "Canon SELPHY CP1500"
    assert config.default_layout_id == "grid_2x2"
    assert set(config.layouts) == {"grid_2x2", "vertical_strip"}
    assert config.layout_for("grid_2x2")["photo_slots"] == [
        [60, 80, 520, 720],
        [620, 80, 520, 720],
        [60, 840, 520, 720],
        [620, 840, 520, 720],
    ]
    assert config.layout_for("vertical_strip")["photo_slots"] == [
        [50, 60, 500, 350],
        [50, 440, 500, 350],
        [50, 820, 500, 350],
        [50, 1200, 500, 350],
    ]
    for layout_id in config.layouts:
        frames = config.frames_for(layout_id)
        names = [frame["path"].name for frame in frames]
        assert len(names) >= 4
        assert names == sorted(names, key=str.casefold)
        assert all(frame["path"].is_file() for frame in frames)
        assert config.default_frame_id_for(layout_id) == "01_black"
    assert not any("기본 프레임을 찾지 못해" in warning for warning in config.frame_scan_warnings)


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
    assert config.live_view_mirror is True
    assert config.default_layout_id == "vertical_strip"


def test_live_view_mirror_can_be_disabled_and_rejects_non_boolean(tmp_path: Path) -> None:
    path = tmp_path / "mirror.json"
    layout = {
        "photo_slots": [[10, 10 + index * 110, 100, 100] for index in range(4)]
    }
    path.write_text(
        json.dumps({"layout": layout, "live_view_mirror": False}),
        encoding="utf-8",
    )
    assert load_config(path, tmp_path, load_operator_settings=False).live_view_mirror is False

    path.write_text(
        json.dumps({"layout": layout, "live_view_mirror": "false"}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="live_view_mirror"):
        load_config(path, tmp_path, load_operator_settings=False)


def test_printer_mode_loads_independently_of_project_operating_config(
    tmp_path: Path,
) -> None:
    path = tmp_path / "printer_modes.json"
    layout = {
        "photo_slots": [[10, 10 + index * 110, 100, 100] for index in range(4)]
    }
    for printer_mode in ("mock", "real"):
        path.write_text(
            json.dumps({"printer_mode": printer_mode, "layout": layout}),
            encoding="utf-8",
        )
        config = load_config(path, tmp_path, load_operator_settings=False)
        assert config.printer_mode == printer_mode


def test_frame_specific_slots_accept_similar_ratio_and_reject_different_group(
    tmp_path: Path,
) -> None:
    frame_directory = tmp_path / "frames" / "grid"
    frame_directory.mkdir(parents=True)
    frame_path = frame_directory / "custom.png"
    Image = pytest.importorskip("PIL.Image")
    Image.new("RGBA", (1200, 1800), (0, 0, 0, 0)).save(frame_path)
    base = {
        "photo_count": 4,
        "output_width": 1200,
        "output_height": 1800,
        "default_layout_id": "grid",
        "layouts": {
            "grid": {
                "frame_directory": str(frame_directory),
                "copy_offsets": [[0, 0]],
                "photo_slots": [
                    [60, 80, 520, 720], [620, 80, 520, 720],
                    [60, 840, 520, 720], [620, 840, 520, 720],
                ],
                "frames": [{
                    "id": "custom",
                    "path": str(frame_path),
                    "photo_slots": [
                        [70, 90, 500, 700], [630, 90, 500, 700],
                        [70, 850, 500, 700], [630, 850, 500, 700],
                    ],
                }],
            }
        },
    }
    path = tmp_path / "custom-slots.json"
    path.write_text(json.dumps(base), encoding="utf-8")

    config = load_config(path, tmp_path, load_operator_settings=False)
    assert config.photo_slots_for("grid", "custom")[0] == [70, 90, 500, 700]
    assert config.layout_for("grid")["slot_aspect_tolerance"] == 0.08

    base["layouts"]["grid"]["frames"][0]["photo_slots"] = [
        [70, 90, 500, 500], [630, 90, 500, 500],
        [70, 850, 500, 500], [630, 850, 500, 500],
    ]
    path.write_text(json.dumps(base), encoding="utf-8")
    with pytest.raises(ValueError, match="사진 비율"):
        load_config(path, tmp_path, load_operator_settings=False)
