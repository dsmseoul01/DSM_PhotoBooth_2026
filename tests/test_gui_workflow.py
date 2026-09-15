from __future__ import annotations

import os
import time
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.config import load_config  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


def test_gui_reaches_result_page_without_blocking(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[1]
    base_config = load_config(root / "config" / "config.json", root)
    config = replace(
        base_config,
        countdown_start=1,
        countdown_interval_ms=1,
        mock_capture_delay_ms=0,
        session_directory=tmp_path / "sessions",
        mock_source_directory=tmp_path / "empty_sources",
    )
    app = QApplication.instance() or QApplication([])
    window = MainWindow(config)

    started_at = time.monotonic()
    window.start_capture()
    while window.stack.currentWidget() is not window.result_page:
        app.processEvents()
        if time.monotonic() - started_at > 5:
            raise AssertionError("GUI 촬영 흐름이 5초 안에 완료되지 않았습니다.")
        time.sleep(0.005)

    assert not window.result_page._pixmap.isNull()
    assert list((tmp_path / "sessions").glob("*/result.jpg"))

    # Let QThread's finished signal clear the references before closing the window.
    while window._thread is not None:
        app.processEvents()
        if time.monotonic() - started_at > 5:
            raise AssertionError("촬영 작업 스레드가 종료되지 않았습니다.")
        time.sleep(0.005)
    window.close()
