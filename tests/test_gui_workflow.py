from __future__ import annotations

import os
import time
from dataclasses import replace
from pathlib import Path
from typing import Callable

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.config import load_config  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from ui.shooting_page import ShootingPage  # noqa: E402


def wait_until(
    app: QApplication, predicate: Callable[[], bool], timeout: float = 5
) -> None:
    started_at = time.monotonic()
    while not predicate():
        app.processEvents()
        if time.monotonic() - started_at > timeout:
            raise AssertionError("GUI 작업이 제한 시간 안에 완료되지 않았습니다.")
        time.sleep(0.005)
    app.processEvents()


def fast_config(tmp_path: Path):
    root = Path(__file__).resolve().parents[1]
    base_config = load_config(root / "config" / "config.json", root)
    return replace(
        base_config,
        countdown_seconds=1,
        countdown_interval_ms=1,
        mock_capture_delay_ms=0,
        mock_print_delay_ms=5,
        session_directory=tmp_path / "sessions",
        mock_source_directory=tmp_path / "empty_sources",
    )


@pytest.mark.parametrize("layout_id", ["grid_2x2", "vertical_strip"])
def test_full_gui_capture_and_mock_print_flow(
    tmp_path: Path, layout_id: str
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))

    assert window.stack.currentWidget() is window.waiting_page
    window.waiting_page.start_button.click()
    app.processEvents()
    assert window.stack.currentWidget() is window.frame_selection_page
    assert window.frame_selection_page.selected_layout_id == "grid_2x2"
    assert window.frame_selection_page.cards["grid_2x2"].property("cardSelected")

    window.frame_selection_page.select_layout(layout_id)
    assert window.frame_selection_page.cards[layout_id].property("cardSelected")
    window.frame_selection_page.capture_button.click()
    wait_until(app, lambda: window.stack.currentWidget() is window.result_page)

    results = list((tmp_path / "sessions").glob("*/result.jpg"))
    assert len(results) == 1
    assert window._thread is None
    assert not window.result_page._pixmap.isNull()
    assert window.result_page._pixmap.width() == 1200
    assert window.result_page._pixmap.height() == 1800
    assert window.result_page._result_path == results[0]
    assert str(tmp_path) not in window.result_page.status_label.text()
    assert layout_id == window._selected_layout_id

    window.result_page.print_button.click()
    window.start_print()  # A duplicate request while busy must be ignored.
    wait_until(app, lambda: window._print_thread is None)
    assert window._printer.print_count == 1
    assert (
        window.result_page.print_status.text()
        == "인쇄가 완료되었습니다 (개발 모드)"
    )
    assert not window.result_page.print_button.isEnabled()
    window.start_print()
    app.processEvents()
    assert window._print_thread is None
    assert window._printer.print_count == 1
    window.close()


def test_shooting_page_labels_capture_progress() -> None:
    app = QApplication.instance() or QApplication([])
    page = ShootingPage()

    page.update_countdown(5, 2, 4)
    app.processEvents()

    assert page.progress_caption.text() == "촬영 횟수"
    assert page.progress.text() == "2 / 4"
    assert page.countdown.text() == "5"


def test_retake_creates_a_new_session(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))

    window.show_frame_selection()
    window.start_capture("grid_2x2")
    wait_until(app, lambda: window.stack.currentWidget() is window.result_page)
    first_result = window._current_result_path

    window.result_page.retake_button.click()
    app.processEvents()
    assert window.stack.currentWidget() is window.frame_selection_page
    window.start_capture("vertical_strip")
    wait_until(app, lambda: window.stack.currentWidget() is window.result_page)

    results = list((tmp_path / "sessions").glob("*/result.jpg"))
    assert len(results) == 2
    assert window._current_result_path != first_result
    assert all(len(list(path.parent.glob("original_*.jpg"))) == 4 for path in results)
    window.close()


def test_close_stops_active_capture_thread(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    config = replace(
        fast_config(tmp_path), countdown_seconds=20, countdown_interval_ms=50
    )
    window = MainWindow(config)
    window.start_capture("grid_2x2")
    thread = window._thread
    assert thread is not None

    window.close()
    app.processEvents()

    assert not thread.isRunning()
