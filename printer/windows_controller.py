from __future__ import annotations

import logging
import threading
from pathlib import Path

from PIL import Image, ImageWin

from printer.base import PrinterController, PrinterError


class WindowsPrinterController(PrinterController):
    """Print JPEG results through the installed Windows printer driver."""

    def __init__(self, printer_name: str) -> None:
        self.configured_name = printer_name.strip()
        self.printer_name: str | None = None
        self._printing = False
        self._lock = threading.Lock()
        self._logger = logging.getLogger("dsm_photo_booth")

    @staticmethod
    def list_printers() -> list[str]:
        try:
            import win32print

            flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            return [str(item[2]) for item in win32print.EnumPrinters(flags)]
        except Exception as exc:
            raise PrinterError(f"Windows 프린터 목록을 읽지 못했습니다: {exc}") from exc

    def connect(self) -> None:
        if not self.configured_name:
            raise PrinterError("config의 printer_name이 비어 있습니다.")
        names = self.list_printers()
        exact = next(
            (name for name in names if name.casefold() == self.configured_name.casefold()),
            None,
        )
        partial = next(
            (name for name in names if self.configured_name.casefold() in name.casefold()),
            None,
        )
        self.printer_name = exact or partial
        if self.printer_name is None:
            raise PrinterError(
                f"Windows에서 '{self.configured_name}' 프린터를 찾지 못했습니다."
            )
        self._logger.info("Windows 프린터 연결 성공: %s", self.printer_name)

    def disconnect(self) -> None:
        self.printer_name = None

    def is_available(self) -> bool:
        if self.printer_name is None or self._printing:
            return False
        try:
            return self.printer_name in self.list_printers()
        except PrinterError:
            return False

    def print_image(self, image_path: Path, copies: int = 1) -> None:
        if copies < 1:
            raise PrinterError("인쇄 매수는 1장 이상이어야 합니다.")
        if not image_path.is_file():
            raise PrinterError("인쇄할 result.jpg 파일을 찾을 수 없습니다.")
        with self._lock:
            if self.printer_name is None:
                raise PrinterError("SELPHY 프린터가 연결되어 있지 않습니다.")
            if self._printing:
                raise PrinterError("이미 인쇄 작업이 진행 중입니다.")
            self._printing = True
        try:
            self._print_with_gdi(image_path, copies)
            self._logger.info(
                "Windows 인쇄 성공: printer=%s, copies=%s, path=%s",
                self.printer_name,
                copies,
                image_path,
            )
        except PrinterError:
            raise
        except Exception as exc:
            raise PrinterError(f"SELPHY 인쇄에 실패했습니다: {exc}") from exc
        finally:
            with self._lock:
                self._printing = False

    def _print_with_gdi(self, image_path: Path, copies: int) -> None:
        import win32con
        import win32gui
        import win32print
        import win32ui

        assert self.printer_name is not None
        handle = win32print.OpenPrinter(self.printer_name)
        dc = None
        try:
            devmode = win32print.GetPrinter(handle, 2)["pDevMode"]
            devmode.Orientation = win32con.DMORIENT_PORTRAIT
            devmode.PaperSize = win32con.DMPAPER_JAPANESE_POSTCARD
            dc_handle = win32gui.CreateDC("WINSPOOL", self.printer_name, devmode)
            dc = win32ui.CreateDCFromHandle(dc_handle)
            width = dc.GetDeviceCaps(win32con.HORZRES)
            height = dc.GetDeviceCaps(win32con.VERTRES)
            with Image.open(image_path) as source:
                image = source.convert("RGB")
                scale = min(width / image.width, height / image.height)
                draw_width = max(1, round(image.width * scale))
                draw_height = max(1, round(image.height * scale))
                left = (width - draw_width) // 2
                top = (height - draw_height) // 2
                dib = ImageWin.Dib(image)
                dc.StartDoc("DSM PHOTO BOOTH")
                for _ in range(copies):
                    dc.StartPage()
                    dib.draw(
                        dc.GetHandleOutput(),
                        (left, top, left + draw_width, top + draw_height),
                    )
                    dc.EndPage()
                dc.EndDoc()
        finally:
            if dc is not None:
                dc.DeleteDC()
            win32print.ClosePrinter(handle)
