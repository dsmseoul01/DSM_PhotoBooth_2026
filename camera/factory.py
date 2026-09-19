from camera.base import CameraController
from camera.digicam_controller import DigiCamControlCameraController
from camera.mock_controller import MockCameraController
from core.config import AppConfig


def create_camera(config: AppConfig) -> CameraController:
    if config.camera_mode == "mock":
        return MockCameraController(config.mock_source_directory, config.mock_capture_delay_ms)
    if config.camera_mode == "real":
        return DigiCamControlCameraController(
            config.digicamcontrol_path, config.camera_command_timeout_seconds,
            config.camera_capture_timeout_seconds, config.camera_file_timeout_seconds,
            config.camera_autofocus, config.digicamcontrol_serial,
            config.camera_recovery_timeout_seconds,
            config.camera_preflight_timeout_seconds,
            config.project_root / "data" / "camera_preflight",
            transfer_mode=config.camera_transfer_mode,
        )
    raise ValueError("camera_mode는 mock 또는 real이어야 합니다.")
