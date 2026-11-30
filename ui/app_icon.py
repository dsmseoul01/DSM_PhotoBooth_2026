from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtGui import QIcon

from core.paths import app_root


APP_ICON_PATH = (
    app_root()
    / "assets"
    / "icons"
    / "DSM_logo_multisize.ico"
)


def load_app_icon() -> QIcon:
    """Load the shared application icon, falling back safely when unavailable."""
    if not APP_ICON_PATH.is_file():
        logging.getLogger("dsm_photo_booth").warning(
            "프로그램 아이콘 파일을 찾지 못했습니다: %s", APP_ICON_PATH
        )
        return QIcon()
    return QIcon(str(APP_ICON_PATH))
