from pathlib import Path

from core.config import load_config


def test_default_project_config_loads() -> None:
    root = Path(__file__).resolve().parents[1]
    config = load_config(root / "config" / "config.json", root)
    assert config.countdown_start == 8
    assert config.photo_count == 4
    assert config.output_width == 1200
    assert config.output_height == 1800
    assert config.mock_camera is True
