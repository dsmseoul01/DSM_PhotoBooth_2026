from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image
from PIL import ImageWin

from printer.base import PrinterError
from printer.windows_controller import (
    SELPHY_CP1500_PRINT_SAFE_SCALE,
    WindowsPrinterController,
    create_safe_print_canvas,
    fit_image_to_rectangle,
    image_is_landscape,
)


@pytest.mark.parametrize(
    ("image_size", "target", "expected"),
    [
        ((1200, 1800), (0, 0, 1200, 1800), (0, 0, 1200, 1800)),
        ((1800, 1200), (0, 0, 1800, 1200), (0, 0, 1800, 1200)),
        ((1200, 1800), (0, 0, 1122, 1661), (7, 0, 1114, 1661)),
        ((1200, 1800), (10, 20, 1010, 1020), (177, 20, 843, 1020)),
        ((1000, 1000), (0, 0, 1200, 1800), (0, 300, 1200, 1500)),
    ],
)
def test_fit_image_stays_inside_target_and_keeps_ratio(image_size, target, expected):
    placement = fit_image_to_rectangle(image_size, target)
    left, top, right, bottom = placement.destination
    assert placement.destination == expected
    assert target[0] <= left < right <= target[2]
    assert target[1] <= top < bottom <= target[3]
    rendered_ratio = (right - left) / (bottom - top)
    original_ratio = image_size[0] / image_size[1]
    assert abs(rendered_ratio - original_ratio) < 0.002


def test_print_orientation_follows_image() -> None:
    assert not image_is_landscape((1200, 1800))
    assert image_is_landscape((1800, 1200))


def test_fit_rejects_invalid_target() -> None:
    with pytest.raises(PrinterError, match="출력 영역"):
        fit_image_to_rectangle((1200, 1800), (0, 0, 0, 1800))


def test_cp1500_safe_canvas_scales_and_centers_without_changing_source() -> None:
    source = Image.new("RGB", (1200, 1800), (12, 34, 56))
    original_bytes = source.tobytes()

    safe_canvas = create_safe_print_canvas(source, SELPHY_CP1500_PRINT_SAFE_SCALE)

    assert safe_canvas.size == (1200, 1800)
    assert source.tobytes() == original_bytes
    # 1200 * .95 = 1140 and 1800 * .95 = 1710.  The remaining 60x90
    # pixels are split evenly around the centered photo.
    assert safe_canvas.width - (2 * 30) == 1140
    assert safe_canvas.height - (2 * 45) == 1710
    assert safe_canvas.getpixel((29, 900)) == (255, 255, 255)
    assert safe_canvas.getpixel((30, 45)) == (12, 34, 56)
    assert safe_canvas.getpixel((1169, 1754)) == (12, 34, 56)
    assert safe_canvas.getpixel((1170, 900)) == (255, 255, 255)
    assert safe_canvas.getpixel((600, 44)) == (255, 255, 255)
    assert safe_canvas.getpixel((600, 1755)) == (255, 255, 255)


def test_safe_area_is_limited_to_cp1500_printers() -> None:
    cp1500 = WindowsPrinterController("Canon SELPHY CP1500")
    other = WindowsPrinterController("Microsoft Print to PDF")

    assert cp1500._uses_cp1500_safe_area()
    assert not other._uses_cp1500_safe_area()


def test_windows_printer_finds_configured_name_and_dispatches_copies(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    printer = WindowsPrinterController("Canon SELPHY CP1500")
    monkeypatch.setattr(
        printer,
        "list_printers",
        lambda: ["Microsoft Print to PDF", "Canon SELPHY CP1500"],
    )
    calls: list[tuple[Path, int]] = []
    monkeypatch.setattr(
        printer, "_print_with_gdi", lambda path, copies: calls.append((path, copies))
    )
    image_path = tmp_path / "result.jpg"
    Image.new("RGB", (1200, 1800), "white").save(image_path)

    printer.connect()
    assert printer.is_available()
    printer.print_image(image_path, 2)

    assert calls == [(image_path, 2)]


def test_windows_printer_reports_missing_device(monkeypatch: pytest.MonkeyPatch) -> None:
    printer = WindowsPrinterController("Canon SELPHY CP1500")
    monkeypatch.setattr(printer, "list_printers", lambda: ["Other Printer"])

    with pytest.raises(PrinterError, match="찾지 못했습니다"):
        printer.connect()


def test_gdi_uses_printable_rectangle_once_per_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import win32con
    import win32gui
    import win32print
    import win32ui

    image_path = tmp_path / "result.jpg"
    Image.new("RGB", (1200, 1800), (12, 34, 56)).save(image_path)
    original_file = image_path.read_bytes()
    devmode = SimpleNamespace(PaperSize=43, Orientation=1, Scale=100, Copies=1, Fields=0)
    caps = {
        "LOGPIXELSX": 300, "LOGPIXELSY": 300,
        "PHYSICALWIDTH": 1181, "PHYSICALHEIGHT": 1748,
        "HORZRES": 1122, "VERTRES": 1661,
        "PHYSICALOFFSETX": 30, "PHYSICALOFFSETY": 44,
    }
    draws: list[tuple[int, int, int, int]] = []
    dib_images: list[Image.Image] = []
    pages: list[str] = []

    class FakeDC:
        def GetDeviceCaps(self, code):
            return next(value for name, value in caps.items()
                        if getattr(win32con, name) == code)

        def GetHandleOutput(self):
            return 123

        def StartDoc(self, _title):
            pages.append("doc")

        def StartPage(self):
            pages.append("start")

        def EndPage(self):
            pages.append("end")

        def EndDoc(self):
            pages.append("done")

        def DeleteDC(self):
            pages.append("deleted")

    class FakeDib:
        def __init__(self, image):
            dib_images.append(image.copy())

        def draw(self, _handle, rectangle):
            draws.append(rectangle)

    monkeypatch.setattr(win32print, "OpenPrinter", lambda _name: 1)
    monkeypatch.setattr(win32print, "GetPrinter", lambda _handle, _level: {
        "pDevMode": devmode, "pPortName": "USB002",
    })
    monkeypatch.setattr(win32print, "DeviceCapabilities", lambda _name, _port, code: (
        (43,) if code == win32con.DC_PAPERS else ("Japanese Postcard",)
    ))
    monkeypatch.setattr(win32print, "DocumentProperties", lambda *_args: 1)
    monkeypatch.setattr(win32print, "ClosePrinter", lambda _handle: None)
    monkeypatch.setattr(win32gui, "CreateDC", lambda *_args: 123)
    monkeypatch.setattr(win32ui, "CreateDCFromHandle", lambda _handle: FakeDC())
    monkeypatch.setattr(ImageWin, "Dib", FakeDib)

    printer = WindowsPrinterController("Canon SELPHY CP1500")
    printer.printer_name = "Canon SELPHY CP1500"
    printer._print_with_gdi(image_path, 3)

    assert draws == [(7, 0, 1114, 1661)] * 3
    assert dib_images[0].size == (1200, 1800)
    assert dib_images[0].getpixel((0, 900)) == (255, 255, 255)
    assert dib_images[0].getpixel((30, 45)) == pytest.approx((12, 34, 56), abs=2)
    assert image_path.read_bytes() == original_file
    assert pages.count("start") == pages.count("end") == 3
    assert devmode.PaperSize == 43
    assert devmode.Scale == 100
    assert devmode.Copies == 1
