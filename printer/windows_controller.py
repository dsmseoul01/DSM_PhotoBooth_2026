from __future__ import annotations

import logging
import math
import threading
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageWin

from printer.base import PrinterController, PrinterError


SELPHY_CP1500_PRINT_SAFE_SCALE = 0.95


@dataclass(frozen=True)
class PrintPlacement:
    target: tuple[int, int, int, int]
    destination: tuple[int, int, int, int]
    scale: float


def fit_image_to_rectangle(
    image_size: tuple[int, int], target: tuple[int, int, int, int]
) -> PrintPlacement:
    """Contain an image in a GDI printable-area rectangle without cropping."""
    image_width, image_height = image_size
    left, top, right, bottom = target
    target_width, target_height = right - left, bottom - top
    if min(image_width, image_height, target_width, target_height) <= 0:
        raise PrinterError("인쇄 이미지 또는 프린터 출력 영역의 크기가 올바르지 않습니다.")
    scale = min(target_width / image_width, target_height / image_height)
    draw_width = max(1, min(target_width, math.floor(image_width * scale + 1e-9)))
    draw_height = max(1, min(target_height, math.floor(image_height * scale + 1e-9)))
    draw_left = left + (target_width - draw_width) // 2
    draw_top = top + (target_height - draw_height) // 2
    return PrintPlacement(
        target, (draw_left, draw_top, draw_left + draw_width, draw_top + draw_height), scale
    )


def image_is_landscape(image_size: tuple[int, int]) -> bool:
    return image_size[0] > image_size[1]


def create_safe_print_canvas(image: Image.Image, scale: float) -> Image.Image:
    """Return a same-sized white canvas with a centered, safely scaled image.

    This is intentionally an in-memory print-only transform.  It never changes
    the source result image used for sessions, QR downloads, or later reprints.
    """
    if not 0 < scale <= 1:
        raise PrinterError("인쇄 안전영역 배율은 0보다 크고 1 이하여야 합니다.")
    width, height = image.size
    if width <= 0 or height <= 0:
        raise PrinterError("인쇄 이미지 크기가 올바르지 않습니다.")

    content_width = max(1, round(width * scale))
    content_height = max(1, round(height * scale))
    resized = image.resize((content_width, content_height), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (width, height), "white")
    try:
        offset = ((width - content_width) // 2, (height - content_height) // 2)
        canvas.paste(resized, offset)
    finally:
        resized.close()
    return canvas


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

    def _uses_cp1500_safe_area(self) -> bool:
        printer_name = self.printer_name or self.configured_name
        return "selphy cp1500" in printer_name.casefold()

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
        image: Image.Image | None = None
        try:
            with Image.open(image_path) as source:
                image = source.convert("RGB")
                safe_scale = (
                    SELPHY_CP1500_PRINT_SAFE_SCALE
                    if self._uses_cp1500_safe_area()
                    else 1.0
                )
                if safe_scale < 1:
                    safe_image = create_safe_print_canvas(image, safe_scale)
                    image.close()
                    image = safe_image
                printer_info = win32print.GetPrinter(handle, 2)
                devmode = printer_info["pDevMode"]
                if devmode is None:
                    raise PrinterError("프린터의 용지 설정을 읽을 수 없습니다.")
                port = printer_info["pPortName"]
                paper_ids = win32print.DeviceCapabilities(
                    self.printer_name, port, win32con.DC_PAPERS
                )
                paper_names = win32print.DeviceCapabilities(
                    self.printer_name, port, win32con.DC_PAPERNAMES
                )
                supported_papers = dict(zip(paper_ids, paper_names))
                postcard_id = win32con.DMPAPER_JAPANESE_POSTCARD
                if postcard_id not in supported_papers:
                    raise PrinterError(
                        "CP1500에서 Postcard 용지를 찾지 못했습니다. "
                        "Windows 프린터 드라이버와 용지 설정을 확인해 주세요."
                    )
                devmode.PaperSize = postcard_id
                devmode.Orientation = (
                    win32con.DMORIENT_LANDSCAPE
                    if image_is_landscape(image.size) else win32con.DMORIENT_PORTRAIT
                )
                # GDI places our bitmap once per page. Suppress any second
                # DEVMODE percentage/copies transform; driver PrintTicket
                # Borderless remains an operator-selected driver preference.
                devmode.Scale = 100
                devmode.Copies = 1
                devmode.Fields |= (
                    win32con.DM_PAPERSIZE | win32con.DM_ORIENTATION
                    | win32con.DM_SCALE | win32con.DM_COPIES
                )
                validated = win32print.DocumentProperties(
                    0, handle, self.printer_name, devmode, devmode,
                    win32con.DM_IN_BUFFER | win32con.DM_OUT_BUFFER,
                )
                if validated != 1:
                    raise PrinterError("프린터가 Postcard 용지·방향 설정을 적용하지 못했습니다.")
                if devmode.PaperSize != postcard_id or devmode.Scale != 100:
                    raise PrinterError("프린터가 Postcard/100% 설정을 변경했습니다. 인쇄를 중단합니다.")

                dc_handle = win32gui.CreateDC("WINSPOOL", self.printer_name, devmode)
                dc = win32ui.CreateDCFromHandle(dc_handle)
                caps = {
                    name: dc.GetDeviceCaps(getattr(win32con, name))
                    for name in (
                        "LOGPIXELSX", "LOGPIXELSY", "PHYSICALWIDTH",
                        "PHYSICALHEIGHT", "HORZRES", "VERTRES",
                        "PHYSICALOFFSETX", "PHYSICALOFFSETY",
                    )
                }
                # GDI's (0, 0) is the printable-area origin, not the physical
                # sheet origin. PHYSICALOFFSET* describes the difference and
                # must not be added to Dib.draw's destination coordinates.
                placement = fit_image_to_rectangle(
                    image.size, (0, 0, caps["HORZRES"], caps["VERTRES"])
                )
                dest = placement.destination
                self._logger.info(
                    "Windows print device: printer=%s, paper_name=%s, paper_id=%s, "
                    "orientation=%s, copies=%s, devmode_scale=%s, "
                    "image_px=%sx%s, image_dpi=%s, caps=%s",
                    self.printer_name, supported_papers[devmode.PaperSize],
                    devmode.PaperSize, devmode.Orientation, copies, devmode.Scale,
                    image.width, image.height, source.info.get("dpi"), caps,
                )
                self._logger.info(
                    "Windows print placement: target=%s, scale=%.8f, "
                    "scaled_width=%s, scaled_height=%s, destination_x=%s, "
                    "destination_y=%s, destination_width=%s, destination_height=%s",
                    placement.target, placement.scale, dest[2] - dest[0],
                    dest[3] - dest[1], dest[0], dest[1],
                    dest[2] - dest[0], dest[3] - dest[1],
                )
                self._logger.info(
                    "Windows print safe area: enabled=%s, scale=%.4f, "
                    "print_canvas_px=%sx%s",
                    safe_scale < 1, safe_scale, image.width, image.height,
                )
                if (caps["HORZRES"] < caps["PHYSICALWIDTH"]
                        or caps["VERTRES"] < caps["PHYSICALHEIGHT"]):
                    self._logger.warning(
                        "프린터가 비출력 영역을 보고했습니다. Windows CP1500 인쇄 "
                        "기본 설정의 Borderless/무테를 확인해 주세요. "
                        "앱은 임의 확대를 적용하지 않습니다."
                    )
                dib = ImageWin.Dib(image)
                dc.StartDoc("DSM PHOTO BOOTH")
                for _ in range(copies):
                    dc.StartPage()
                    dib.draw(dc.GetHandleOutput(), dest)
                    dc.EndPage()
                dc.EndDoc()
        finally:
            if image is not None:
                image.close()
            if dc is not None:
                dc.DeleteDC()
            win32print.ClosePrinter(handle)
