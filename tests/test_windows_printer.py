from pathlib import Path

import pytest
from PIL import Image

from printer.base import PrinterError
from printer.windows_controller import WindowsPrinterController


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
