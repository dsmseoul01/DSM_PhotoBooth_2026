from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from core.config import load_config
from core.logging_setup import setup_logging
from ui.app_icon import load_app_icon
from ui.main_window import MainWindow


def main() -> int:
    project_root = Path(__file__).resolve().parent
    config = load_config(project_root / "config" / "config.json", project_root)
    logger = setup_logging(config.logs_directory)
    logger.info("프로그램 실행 (mock_camera=%s)", config.mock_camera)

    app = QApplication(sys.argv)
    app.setApplicationName("DSM Photo Booth")
    app.setStyle("Fusion")
    app_icon = load_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    window = MainWindow(config)
    if not app_icon.isNull():
        window.setWindowIcon(app_icon)
    window.showFullScreen() if config.kiosk_fullscreen else window.show()
    exit_code = app.exec()
    logger.info("프로그램 종료 (exit_code=%s)", exit_code)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
