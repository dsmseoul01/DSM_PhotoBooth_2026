from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class PrinterError(RuntimeError):
    """A recoverable printer failure."""


class PrinterController(ABC):
    """Printer boundary for the future Windows/SELPHY implementation."""

    @abstractmethod
    def connect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def disconnect(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def is_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def print_image(self, image_path: Path) -> None:
        raise NotImplementedError

    def reconnect(self) -> None:
        self.disconnect()
        self.connect()
