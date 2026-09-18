from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class OperatorSettings:
    countdown_seconds: int
    capture_count: int
    max_print_copies: int
    first_countdown_seconds: int | None = None
    hide_mouse_cursor: bool = False
    fullscreen_mode: bool = False

    def __post_init__(self) -> None:
        if self.first_countdown_seconds is None:
            object.__setattr__(self, "first_countdown_seconds", self.countdown_seconds)
        if not 3 <= self.countdown_seconds <= 10:
            raise ValueError("이후 촬영 카운트다운은 3~10초 사이여야 합니다.")
        if not 3 <= int(self.first_countdown_seconds) <= 15:
            raise ValueError("첫 촬영 카운트다운은 3~15초 사이여야 합니다.")
        if not 4 <= self.capture_count <= 8:
            raise ValueError("촬영 장수는 4~8장 사이여야 합니다.")
        if not 1 <= self.max_print_copies <= 8:
            raise ValueError("최대 인쇄 매수는 1~8장 사이여야 합니다.")


class OperatorSettingsStore:
    """Loads and atomically persists event-day settings outside Git."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._logger = logging.getLogger("dsm_photo_booth")

    def load(self, defaults: OperatorSettings) -> OperatorSettings:
        if not self.path.is_file():
            return defaults
        try:
            with self.path.open("r", encoding="utf-8") as settings_file:
                data = json.load(settings_file)
            return OperatorSettings(
                countdown_seconds=int(
                    data.get("countdown_seconds", defaults.countdown_seconds)
                ),
                capture_count=int(data.get("capture_count", defaults.capture_count)),
                max_print_copies=int(
                    data.get("max_print_copies", defaults.max_print_copies)
                ),
                first_countdown_seconds=int(
                    data.get(
                        "first_countdown_seconds",
                        defaults.first_countdown_seconds,
                    )
                ),
                hide_mouse_cursor=bool(
                    data.get("hide_mouse_cursor", defaults.hide_mouse_cursor)
                ),
                fullscreen_mode=bool(
                    data.get("fullscreen_mode", defaults.fullscreen_mode)
                ),
            )
        except Exception:
            self._logger.exception(
                "운영 설정을 읽지 못해 기본값을 사용합니다: %s", self.path
            )
            return defaults

    def save(self, settings: OperatorSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.path.with_name(f"{self.path.name}.tmp")
        try:
            with temporary_path.open("w", encoding="utf-8", newline="\n") as output:
                json.dump(asdict(settings), output, ensure_ascii=False, indent=2)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            temporary_path.replace(self.path)
            self._logger.info("운영 설정 저장: %s", self.path)
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise
