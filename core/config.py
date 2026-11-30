from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from core.frame_catalog import discover_frames
from core.operator_settings import OperatorSettings, OperatorSettingsStore


DEFAULT_SLOT_ASPECT_TOLERANCE = 0.08


@dataclass(frozen=True)
class AppConfig:
    project_root: Path
    first_countdown_seconds: int
    countdown_seconds: int
    countdown_interval_ms: int
    photo_count: int
    capture_count: int
    max_print_copies: int
    hide_mouse_cursor: bool
    output_width: int
    output_height: int
    output_dpi: int
    jpeg_quality: int
    session_directory: Path
    logs_directory: Path
    frame_path: Path
    camera_mode: str
    printer_mode: str
    printer_name: str
    mock_capture_delay_ms: int
    mock_print_delay_ms: int
    mock_source_directory: Path
    kiosk_fullscreen: bool
    admin_pin: str
    operator_settings_path: Path
    default_layout_id: str
    layouts: dict[str, dict[str, Any]]
    frame_scan_warnings: tuple[str, ...]
    digicamcontrol_path: Path = Path("C:/Program Files (x86)/digiCamControl/CameraControlRemoteCmd.exe")
    digicamcontrol_serial: str = ""
    camera_command_timeout_seconds: float = 20
    camera_capture_timeout_seconds: float = 20
    camera_file_timeout_seconds: float = 30
    camera_recovery_timeout_seconds: float = 20
    camera_preflight_timeout_seconds: float = 20
    camera_autofocus: bool = True
    live_view_enabled: bool = False
    live_view_mirror: bool = True
    camera_transfer_mode: str = "pc_and_camera"
    qr_upload_enabled: bool = False
    qr_upload_endpoint: str = ""

    @property
    def countdown_start(self) -> int:
        """Compatibility alias for the first prototype."""
        return self.countdown_seconds

    @property
    def mock_camera(self) -> bool:
        """Compatibility alias for the first prototype."""
        return self.camera_mode == "mock"

    @property
    def layout(self) -> dict[str, Any]:
        """Compatibility alias returning the configured default layout."""
        return self.layout_for(self.default_layout_id)

    def layout_for(self, layout_id: str) -> dict[str, Any]:
        try:
            return self.layouts[layout_id]
        except KeyError as exc:
            raise ValueError(f"지원하지 않는 레이아웃입니다: {layout_id}") from exc

    def frames_for(self, layout_id: str) -> list[dict[str, Any]]:
        return list(self.layout_for(layout_id).get("frames", []))

    def default_frame_id_for(self, layout_id: str) -> str:
        layout = self.layout_for(layout_id)
        frames = self.frames_for(layout_id)
        default_id = str(layout.get("default_frame_id", ""))
        if frames and default_id not in {str(frame["id"]) for frame in frames}:
            raise ValueError(f"{layout_id}의 기본 프레임을 찾을 수 없습니다.")
        return default_id

    def frame_for(self, layout_id: str, frame_id: str) -> dict[str, Any]:
        for frame in self.frames_for(layout_id):
            if str(frame.get("id")) == frame_id:
                return frame
        raise ValueError(f"지원하지 않는 프레임입니다: {layout_id}/{frame_id}")

    def photo_slots_for(
        self, layout_id: str, frame_id: str | None = None
    ) -> list[list[int]]:
        layout = self.layout_for(layout_id)
        if frame_id:
            frame = self.frame_for(layout_id, frame_id)
            if "photo_slots" in frame:
                return [list(slot) for slot in frame["photo_slots"]]
        return [list(slot) for slot in layout.get("photo_slots", [])]


def _resolve(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def _normalize_photo_slots(
    raw_slots: Any,
    *,
    owner: str,
    photo_count: int,
    canvas_size: tuple[int, int],
    copy_offsets: list[list[int]],
    reference_aspect: float | None = None,
    aspect_tolerance: float = DEFAULT_SLOT_ASPECT_TOLERANCE,
) -> list[list[int]]:
    if not isinstance(raw_slots, list) or len(raw_slots) != photo_count:
        raise ValueError(f"{owner}의 photo_slots 개수는 photo_count와 같아야 합니다.")
    slots: list[list[int]] = []
    for raw_slot in raw_slots:
        if not isinstance(raw_slot, (list, tuple)) or len(raw_slot) != 4:
            raise ValueError(
                f"{owner}의 photo_slots 항목은 [x, y, width, height]여야 합니다."
            )
        slot = [int(value) for value in raw_slot]
        x, y, slot_width, slot_height = slot
        if x < 0 or y < 0 or slot_width < 1 or slot_height < 1:
            raise ValueError(f"{owner}의 사진 배치 좌표가 올바르지 않습니다.")
        if reference_aspect is not None:
            deviation = abs((slot_width / slot_height) / reference_aspect - 1)
            if deviation > aspect_tolerance:
                raise ValueError(
                    f"{owner}의 사진 비율이 기본 레이아웃에서 "
                    f"{deviation:.1%} 벗어났습니다 (허용 {aspect_tolerance:.0%})."
                )
        for offset_x, offset_y in copy_offsets:
            if (
                x + offset_x < 0
                or y + offset_y < 0
                or x + offset_x + slot_width > canvas_size[0]
                or y + offset_y + slot_height > canvas_size[1]
            ):
                raise ValueError(f"{owner}의 사진 배치 영역이 캔버스를 벗어납니다.")
        slots.append(slot)
    return slots


def load_config(
    path: Path,
    project_root: Path | None = None,
    *,
    load_operator_settings: bool = True,
) -> AppConfig:
    root = (project_root or path.resolve().parent.parent).resolve()
    with path.open("r", encoding="utf-8") as config_file:
        data = json.load(config_file)

    countdown = int(data.get("countdown_seconds", data.get("countdown_start", 8)))
    first_countdown = int(data.get("first_countdown_seconds", countdown))
    photo_count = int(data.get("photo_count", 4))
    capture_count = int(data.get("capture_count", photo_count))
    max_print_copies = int(data.get("max_print_copies", 1))
    hide_mouse_cursor = bool(data.get("hide_mouse_cursor", False))
    kiosk_fullscreen = bool(
        data.get("fullscreen_mode", data.get("kiosk_fullscreen", False))
    )
    width = int(data.get("output_width", 1200))
    height = int(data.get("output_height", 1800))
    if countdown < 0:
        raise ValueError("countdown_seconds는 0 이상이어야 합니다.")
    if first_countdown < 0:
        raise ValueError("first_countdown_seconds는 0 이상이어야 합니다.")
    if photo_count < 1:
        raise ValueError("photo_count는 1 이상이어야 합니다.")
    if capture_count < photo_count:
        raise ValueError("capture_count는 photo_count 이상이어야 합니다.")
    if width < 1 or height < 1:
        raise ValueError("출력 크기는 1px 이상이어야 합니다.")

    camera_mode = str(
        data.get("camera_mode", "mock" if data.get("mock_camera", True) else "real")
    ).lower()
    printer_mode = str(
        data.get("printer_mode", "mock" if data.get("mock_printer", True) else "real")
    ).lower()
    if camera_mode not in {"mock", "real"}:
        raise ValueError("camera_mode는 mock 또는 real이어야 합니다.")
    if printer_mode not in {"mock", "real"}:
        raise ValueError("printer_mode는 mock 또는 real이어야 합니다.")

    layouts = data.get("layouts")
    camera_timeouts = {}
    for key, default in (("camera_command_timeout_seconds", 20),
                         ("camera_capture_timeout_seconds", 20),
                         ("camera_file_timeout_seconds", 30),
                         ("camera_recovery_timeout_seconds", 20),
                         ("camera_preflight_timeout_seconds", 20)):
        value = float(data.get(key, default))
        if not 1 <= value <= 300:
            raise ValueError(f"{key}는 1~300초여야 합니다.")
        camera_timeouts[key] = value
    if not isinstance(data.get("camera_autofocus", True), bool):
        raise ValueError("camera_autofocus는 true 또는 false여야 합니다.")
    camera_transfer_mode = data.get("camera_transfer_mode", "pc_and_camera")
    if camera_transfer_mode not in {"pc_only", "pc_and_camera"}:
        raise ValueError("camera_transfer_mode는 pc_only 또는 pc_and_camera여야 합니다.")
    if not isinstance(data.get("live_view_enabled", False), bool):
        raise ValueError("live_view_enabled는 true 또는 false여야 합니다.")
    if not isinstance(data.get("live_view_mirror", True), bool):
        raise ValueError("live_view_mirror는 true 또는 false여야 합니다.")
    if not isinstance(data.get("qr_upload_enabled", False), bool):
        raise ValueError("qr_upload_enabled는 true 또는 false여야 합니다.")
    if not layouts:
        legacy_layout = dict(data.get("layout", {}))
        layouts = {"vertical_strip": legacy_layout}
    layouts = {str(key): dict(value) for key, value in dict(layouts).items()}
    default_layout_id = str(data.get("default_layout_id", next(iter(layouts), "")))
    if default_layout_id not in layouts:
        raise ValueError("default_layout_id가 layouts에 존재하지 않습니다.")
    frame_scan_warnings: list[str] = []
    for layout_id, layout in layouts.items():
        copy_offsets = [
            [int(value) for value in raw_offset]
            for raw_offset in layout.get("copy_offsets", [[0, 0]])
        ]
        if not copy_offsets or any(len(offset) != 2 for offset in copy_offsets):
            raise ValueError(f"{layout_id}의 copy_offsets가 올바르지 않습니다.")
        layout["copy_offsets"] = copy_offsets
        layout["photo_slots"] = _normalize_photo_slots(
            layout.get("photo_slots", []),
            owner=layout_id,
            photo_count=photo_count,
            canvas_size=(width, height),
            copy_offsets=copy_offsets,
        )
        base_width, base_height = layout["photo_slots"][0][2:]
        base_aspect = base_width / base_height
        aspect_tolerance = float(
            layout.get("slot_aspect_tolerance", DEFAULT_SLOT_ASPECT_TOLERANCE)
        )
        if not 0 <= aspect_tolerance <= 0.25:
            raise ValueError(
                f"{layout_id}의 slot_aspect_tolerance는 0~0.25여야 합니다."
            )
        layout["slot_aspect_tolerance"] = aspect_tolerance
        normalized_frames: list[dict[str, Any]] = []
        frame_ids: set[str] = set()
        for raw_frame in layout.get("frames", []):
            frame = dict(raw_frame)
            frame_id = str(frame.get("id", "")).strip()
            if not frame_id or frame_id in frame_ids:
                raise ValueError(f"{layout_id}의 frame id가 없거나 중복되었습니다.")
            frame_ids.add(frame_id)
            frame["id"] = frame_id
            frame.pop("display_name", None)
            frame["path"] = _resolve(root, str(frame.get("path", "")))
            if "photo_slots" in frame:
                frame["photo_slots"] = _normalize_photo_slots(
                    frame["photo_slots"],
                    owner=f"{layout_id}/{frame_id}",
                    photo_count=photo_count,
                    canvas_size=(width, height),
                    copy_offsets=copy_offsets,
                    reference_aspect=base_aspect,
                    aspect_tolerance=aspect_tolerance,
                )
            normalized_frames.append(frame)
        frame_directory = _resolve(
            root,
            str(
                layout.get(
                    "frame_directory", f"assets/frames/{layout_id}"
                )
            ),
        )
        layout["frame_directory"] = frame_directory
        discovered_frames, warnings = discover_frames(
            frame_directory,
            normalized_frames,
            (width, height),
            list(layout.get("photo_slots", [])),
            copy_offsets,
        )
        layout["frames"] = discovered_frames
        frame_scan_warnings.extend(f"{layout_id}: {message}" for message in warnings)
        default_frame_id = str(layout.get("default_frame_id", ""))
        discovered_ids = {str(frame["id"]) for frame in discovered_frames}
        if discovered_frames and default_frame_id not in discovered_ids:
            layout["default_frame_id"] = str(discovered_frames[0]["id"])
            frame_scan_warnings.append(
                f"{layout_id}: 기본 프레임을 찾지 못해 {discovered_frames[0]['id']} 사용"
            )

    operator_settings_path = _resolve(
        root, data.get("operator_settings_path", "config/operator_settings.json")
    )
    defaults = OperatorSettings(
        countdown_seconds=countdown,
        capture_count=capture_count,
        max_print_copies=max_print_copies,
        first_countdown_seconds=first_countdown,
        hide_mouse_cursor=hide_mouse_cursor,
        fullscreen_mode=kiosk_fullscreen,
    )
    effective_settings = (
        OperatorSettingsStore(operator_settings_path).load(defaults)
        if load_operator_settings
        else defaults
    )

    return AppConfig(
        project_root=root,
        first_countdown_seconds=effective_settings.first_countdown_seconds,
        countdown_seconds=effective_settings.countdown_seconds,
        countdown_interval_ms=max(1, int(data.get("countdown_interval_ms", 1000))),
        photo_count=photo_count,
        capture_count=effective_settings.capture_count,
        max_print_copies=effective_settings.max_print_copies,
        hide_mouse_cursor=effective_settings.hide_mouse_cursor,
        output_width=width,
        output_height=height,
        output_dpi=int(data.get("output_dpi", 300)),
        jpeg_quality=int(data.get("jpeg_quality", 95)),
        session_directory=_resolve(root, data.get("session_directory", "sessions")),
        logs_directory=_resolve(root, data.get("logs_directory", "logs")),
        frame_path=_resolve(root, data.get("frame_path", "assets/frame.png")),
        camera_mode=camera_mode,
        printer_mode=printer_mode,
        printer_name=str(data.get("printer_name", "Canon SELPHY CP1500")).strip(),
        mock_capture_delay_ms=max(0, int(data.get("mock_capture_delay_ms", 150))),
        mock_print_delay_ms=max(0, int(data.get("mock_print_delay_ms", 700))),
        mock_source_directory=_resolve(root, data.get("mock_source_directory", "test_images")),
        kiosk_fullscreen=effective_settings.fullscreen_mode,
        admin_pin=str(data.get("admin_pin", "1234")),
        operator_settings_path=operator_settings_path,
        default_layout_id=default_layout_id,
        layouts=layouts,
        frame_scan_warnings=tuple(frame_scan_warnings),
        digicamcontrol_path=_resolve(root, data.get("digicamcontrol_path",
            "C:/Program Files (x86)/digiCamControl/CameraControlRemoteCmd.exe")),
        digicamcontrol_serial=str(data.get("digicamcontrol_serial", "")).strip(),
        camera_autofocus=data.get("camera_autofocus", True),
        camera_transfer_mode=camera_transfer_mode,
        live_view_enabled=data.get("live_view_enabled", False),
        live_view_mirror=data.get("live_view_mirror", True),
        qr_upload_enabled=data.get("qr_upload_enabled", False),
        qr_upload_endpoint=str(data.get("qr_upload_endpoint", "")).strip(),
        **camera_timeouts,
    )
