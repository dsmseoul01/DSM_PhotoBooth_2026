from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class CameraError(RuntimeError):
    """A recoverable camera or image-transfer failure."""


class CameraController(ABC):
    """Camera boundary. A future digiCamControl adapter implements only this API."""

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
