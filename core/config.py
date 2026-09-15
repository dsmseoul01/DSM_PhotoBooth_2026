from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class AppConfig:
    project_root: Path
    countdown_start: int
    countdown_interval_ms: int
    photo_count: int
    output_width: int
    output_height: int
    output_dpi: int
    jpeg_quality: int
    session_directory: Path
    logs_directory: Path
    frame_path: Path
    mock_camera: bool
    mock_capture_delay_ms: int
    mock_source_directory: Path
    kiosk_fullscreen: bool
    layout: dict[str, Any]


def _resolve(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def load_config(path: Path, project_root: Path | None = None) -> AppConfig:
    root = (project_root or path.resolve().parent.parent).resolve()
    with path.open("r", encoding="utf-8") as config_file:
        data = json.load(config_file)

    countdown = int(data.get("countdown_start", 8))
    photo_count = int(data.get("photo_count", 4))
    width = int(data.get("output_width", 1200))
    height = int(data.get("output_height", 1800))
    if countdown < 0:
        raise ValueError("countdown_start는 0 이상이어야 합니다.")
    if photo_count < 1:
        raise ValueError("photo_count는 1 이상이어야 합니다.")
    if width < 1 or height < 1:
        raise ValueError("출력 크기는 1px 이상이어야 합니다.")

    return AppConfig(
        project_root=root,
        countdown_start=countdown,
        countdown_interval_ms=max(1, int(data.get("countdown_interval_ms", 1000))),
        photo_count=photo_count,
        output_width=width,
        output_height=height,
        output_dpi=int(data.get("output_dpi", 300)),
        jpeg_quality=int(data.get("jpeg_quality", 95)),
        session_directory=_resolve(root, data.get("session_directory", "sessions")),
        logs_directory=_resolve(root, data.get("logs_directory", "logs")),
        frame_path=_resolve(root, data.get("frame_path", "assets/frame.png")),
        mock_camera=bool(data.get("mock_camera", True)),
        mock_capture_delay_ms=max(0, int(data.get("mock_capture_delay_ms", 150))),
        mock_source_directory=_resolve(root, data.get("mock_source_directory", "test_images")),
        kiosk_fullscreen=bool(data.get("kiosk_fullscreen", False)),
        layout=dict(data.get("layout", {})),
    )
