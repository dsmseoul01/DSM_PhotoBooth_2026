from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    """Folder that holds config/, assets/, sessions/ and logs/.

    Source run: the project folder. PyInstaller EXE: the folder containing the
    .exe, so operators can edit config and swap frames without rebuilding.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]
