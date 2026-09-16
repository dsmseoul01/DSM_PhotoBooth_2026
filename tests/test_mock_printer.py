from pathlib import Path

import pytest
from PIL import Image

from printer.base import PrinterError
from printer.mock_controller import MockPrinterController


def test_mock_printer_validates_and_records_print(tmp_path: Path) -> None:
    image_path = tmp_path / "result.jpg"
    Image.new("RGB", (120, 180), "white").save(image_path)
    printer = MockPrinterController(print_delay_ms=0)
    printer.connect()

    printer.print_image(image_path)

    assert printer.print_count == 1
    assert printer.last_printed_path == image_path
    assert printer.is_available()


def test_mock_printer_rejects_missing_image(tmp_path: Path) -> None:
    printer = MockPrinterController(print_delay_ms=0)
    printer.connect()
    with pytest.raises(PrinterError):
        printer.print_image(tmp_path / "missing.jpg")


def test_mock_printer_records_requested_copy_count(tmp_path: Path) -> None:
    image_path = tmp_path / "result.jpg"
    Image.new("RGB", (120, 180), "white").save(image_path)
    printer = MockPrinterController(print_delay_ms=0)
    printer.connect()

    printer.print_image(image_path, copies=3)

    assert printer.print_count == 3
    assert printer.print_jobs == 1
    assert printer.last_copy_count == 3
