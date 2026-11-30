from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from PySide6.QtGui import QFontDatabase

from core.paths import app_root


ALLURA_FONT_PATH = (
    app_root() / "assets" / "fonts" / "Allura-Regular.ttf"
)


@lru_cache(maxsize=1)
def load_allura_font() -> str | None:
    """Register Allura once and return its family, or None for safe fallback."""
    logger = logging.getLogger("dsm_photo_booth")
    if not ALLURA_FONT_PATH.is_file():
        logger.warning("Allura 폰트 파일을 찾지 못했습니다: %s", ALLURA_FONT_PATH)
        return None
    font_id = QFontDatabase.addApplicationFont(str(ALLURA_FONT_PATH))
    if font_id < 0:
        logger.warning("Allura 폰트를 불러오지 못했습니다: %s", ALLURA_FONT_PATH)
        return None
    families = QFontDatabase.applicationFontFamilies(font_id)
    if not families:
        logger.warning("Allura 폰트 family 정보를 찾지 못했습니다.")
        return None
    return families[0]
