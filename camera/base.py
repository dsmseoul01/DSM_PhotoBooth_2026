from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum
from pathlib import Path


class CameraError(RuntimeError):
    """A recoverable camera or image-transfer failure."""


class TransientCameraError(CameraError):
    """A temporary initialization failure that may succeed on retry."""


class CameraState(str, Enum):
    DISCONNECTED = "disconnected"
    INITIALIZING = "initializing"
    READY = "ready"
    ERROR = "error"


class CameraController(ABC):
    """Camera boundary shared by the mock and digiCamControl adapters."""

    def prepare_capture(self) -> None:
        """Prepare one capture session before its first countdown."""
        if not self.is_connected():
            self.connect()

    def preflight(self) -> None:
        """Verify that the camera can accept capture work without firing it."""
        self.connect()
        self.prepare_capture()

    def check_ready(self) -> None:
        """Perform the lightest safe readiness check used by the home screen."""
        self.preflight()

    def is_ready(self) -> bool:
        """Return whether preflight completed and capture may be started."""
        return self.is_connected()

    def cancel_pending_operation(self) -> None:
        """Request cancellation when an adapter supports it."""

    @abstractmethod
    def connect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def disconnect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def is_connected(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def capture(self, target_path: Path) -> Path:
        """Capture one photo and atomically leave a valid JPEG at target_path."""
        raise NotImplementedError

    @abstractmethod
    def start_live_view(self) -> None:
        """Start the shooting-screen preview stream when supported."""
        raise NotImplementedError

    @abstractmethod
    def stop_live_view(self) -> None:
        """Stop preview resources without disconnecting the camera."""
        raise NotImplementedError

    @abstractmethod
    def is_live_view_active(self) -> bool:
        raise NotImplementedError

    def reconnect(self) -> None:
        self.disconnect()
        self.connect()
