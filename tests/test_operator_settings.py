from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.config import load_config
from core.operator_settings import OperatorSettings, OperatorSettingsStore


def test_operator_settings_are_saved_and_loaded_atomically(tmp_path: Path) -> None:
    path = tmp_path / "config" / "operator_settings.json"
    store = OperatorSettingsStore(path)
    expected = OperatorSettings(
        countdown_seconds=6, capture_count=7, max_print_copies=4
    )

    store.save(expected)
    loaded = store.load(OperatorSettings(8, 4, 1))

    assert loaded == expected
    assert path.is_file()
    assert not path.with_name("operator_settings.json.tmp").exists()


@pytest.mark.parametrize(
    "values",
    [(2, 4, 1), (11, 4, 1), (5, 3, 1), (5, 9, 1), (5, 4, 0), (5, 4, 9)],
)
def test_operator_settings_reject_out_of_range_values(
    values: tuple[int, int, int]
) -> None:
    with pytest.raises(ValueError):
        OperatorSettings(*values)


def test_operator_settings_allow_eight_print_copies() -> None:
    assert OperatorSettings(8, 4, 8).max_print_copies == 8


def test_saved_operator_settings_are_loaded_on_next_start(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    config_data = json.loads((root / "config" / "config.json").read_text("utf-8"))
    settings_path = tmp_path / "operator_settings.json"
    config_data["operator_settings_path"] = str(settings_path)
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(config_data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    OperatorSettingsStore(settings_path).save(OperatorSettings(5, 8, 2))

    config = load_config(config_path, root)

    assert config.countdown_seconds == 5
    assert config.capture_count == 8
    assert config.max_print_copies == 2
