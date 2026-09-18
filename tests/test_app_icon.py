from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from ui.app_icon import APP_ICON_PATH, load_app_icon  # noqa: E402


def test_application_icon_asset_loads() -> None:
    app = QApplication.instance() or QApplication([])

    icon = load_app_icon()

    assert APP_ICON_PATH.is_file()
    assert not icon.isNull()
    app.processEvents()

