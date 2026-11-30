from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from core.config import load_config
from core.logging_setup import setup_logging
from core.paths import app_root
from ui.app_icon import load_app_icon
from ui.main_window import MainWindow
from ui.dialogs import show_user_warning


def main() -> int:
    project_root = app_root()
    app = QApplication(sys.argv)
    app.setApplicationName("DSM Photo Booth")
    app.setStyle("Fusion")
    try:
        config = load_config(project_root / "config" / "config.json", project_root)
    except (ValueError, OSError) as exc:
        show_user_warning(None, window_title="설정 오류", message=str(exc))
        return 1
    logger = setup_logging(config.logs_directory)
    logger.info("프로그램 실행 (camera_mode=%s)", config.camera_mode)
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
