"""Hide digiCamControl's Live View window without stopping its JPEG feed."""

from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

from camera.digicam_controller import camera_control_process_identity


def hide_dcc_live_view_window(timeout: float = 1.5) -> str:
    """Hide only a Live View window owned by CameraControl.exe.

    LiveViewWnd_Hide stops the feed, so use Windows SW_HIDE instead. A
    missing/unhideable window is an error: the kiosk must not leave it covering
    the shooting screen.
    """
    import win32gui
    import win32process

    process_ids = camera_control_process_identity()
    if not process_ids:
        raise OSError("digiCamControl 프로세스를 찾을 수 없습니다")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindowAsync.restype = wintypes.BOOL
    deadline = time.monotonic() + timeout

    while True:
        matches: list[tuple[int, str]] = []

        def collect(hwnd: int, _extra: object) -> None:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if pid not in process_ids:
                return
            title = win32gui.GetWindowText(hwnd)
            if title.casefold().startswith("live view -"):
                matches.append((hwnd, title))

        win32gui.EnumWindows(collect, None)
        for hwnd, title in matches:
            if win32gui.IsWindowVisible(hwnd):
                user32.ShowWindowAsync(hwnd, 0)  # SW_HIDE; not DCC's stream-stop command.
            if not win32gui.IsWindowVisible(hwnd):
                return (
                    f"SW_HIDE hwnd={hwnd}, "
                    f"pid={win32process.GetWindowThreadProcessId(hwnd)[1]}, title={title}"
                )
        if time.monotonic() >= deadline:
            raise OSError("digiCamControl Live View 창을 안전하게 숨기지 못했습니다")
        time.sleep(0.05)
