from dataclasses import replace
from pathlib import Path
import time

import pytest
from PySide6.QtWidgets import QApplication

from camera.base import CameraError, CameraState, TransientCameraError
from camera.mock_controller import MockCameraController
from test_gui_workflow import fast_config, wait_until, close_test_window, select_photos_and_finish
from test_real_camera import FakeRemote
from ui.main_window import MainWindow
from workers.camera_status_worker import CameraStatusWorker


def test_real_missing_dcc_keeps_app_usable(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(replace(fast_config(tmp_path), camera_mode="real",
                               digicamcontrol_path=tmp_path / "missing.exe"))
    wait_until(app, lambda: not window._is_busy())
    assert window.stack.currentWidget() is window.waiting_page
    assert not window.waiting_page.request_start()
    assert "digicamcontrol_path" in window.waiting_page.error_label.text()
    assert window.waiting_page.camera_refresh_button.isEnabled()
    window.show_waiting()
    assert "digicamcontrol_path" in window.waiting_page.error_label.text()
    close_test_window(window)


def test_failed_shot_retry_preserves_session_and_first_photo(tmp_path):
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))
    capture = window._camera.capture
    failed_once = False

    def flaky_capture(target):
        nonlocal failed_once
        if target.name == "original_02.jpg" and not failed_once:
            failed_once = True
            raise CameraError("USB 연결을 확인해 주세요.")
        return capture(target)

    window._camera.capture = flaky_capture
    window.start_capture("grid_2x2")
    wait_until(app, lambda: not window._is_busy())
    session = window._current_session
    assert session is not None
    first = session.original_path(1).read_bytes()
    assert window.stack.currentWidget() is window.shooting_page
    assert not window.shooting_page.retry_button.isHidden()
    assert "USB" in window.shooting_page.message.text()
    window.shooting_page.retry_button.click()
    wait_until(app, lambda: not window._is_busy())
    assert window._current_session is session
    assert session.original_path(1).read_bytes() == first
    assert len(list(session.directory.glob("original_*.jpg"))) == 4
    assert window.stack.currentWidget() is window.photo_selection_page
    close_test_window(window)


def test_camera_status_probe_does_not_block_gui_or_start_two_workers(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])

    class SlowCamera(MockCameraController):
        def connect(self):
            time.sleep(0.15)
            super().connect()

    camera = SlowCamera(tmp_path, 0)
    monkeypatch.setattr("ui.main_window.create_camera", lambda config: camera)
    window = MainWindow(replace(fast_config(tmp_path), camera_mode="real"))
    running = window._camera_thread
    assert running is not None
    assert "준비 중" in window.waiting_page.camera_status.text()
    assert not window.waiting_page.request_start()
    window._connect_camera()
    assert window._camera_thread is running
    window._show_busy_close_warning = lambda: None
    assert not window.close()
    wait_until(app, lambda: not window._is_busy())
    assert camera.is_connected()
    assert window._camera_state is CameraState.READY
    assert "연결됨" in window.waiting_page.camera_status.text()
    assert window.waiting_page.request_start()
    close_test_window(window)


def test_transient_preflight_failures_stay_initializing_until_ready(
    tmp_path, monkeypatch
):
    app = QApplication.instance() or QApplication([])

    class FlappingCamera(MockCameraController):
        def __init__(self):
            super().__init__(tmp_path, 0)
            self.attempts = 0

        def preflight(self):
            self.attempts += 1
            time.sleep(0.03)
            if self.attempts < 3:
                raise TransientCameraError("RemoteCmd가 준비 중입니다")
            self.connect()

    camera = FlappingCamera()
    monkeypatch.setattr("ui.main_window.create_camera", lambda config: camera)
    window = MainWindow(replace(fast_config(tmp_path), camera_mode="real"))
    assert window._camera_state is CameraState.INITIALIZING
    assert "준비 중" in window.waiting_page.camera_status.text()
    assert window.waiting_page.error_label.isHidden()
    assert window.waiting_page.camera_refresh_button.isHidden()

    wait_until(app, lambda: not window._is_busy(), timeout=4)
    assert camera.attempts == 3
    assert window._camera_state is CameraState.READY
    assert "연결됨" in window.waiting_page.camera_status.text()
    assert window.waiting_page.error_label.isHidden()
    assert window.waiting_page.camera_refresh_button.isHidden()
    close_test_window(window)


def test_status_worker_stops_after_consecutive_transient_failures(tmp_path):
    class AlwaysBusyCamera(MockCameraController):
        def __init__(self):
            super().__init__(tmp_path, 0)
            self.attempts = 0

        def preflight(self):
            self.attempts += 1
            raise TransientCameraError("아직 준비되지 않음")

    camera = AlwaysBusyCamera()
    worker = CameraStatusWorker(
        camera, max_failures=3, initialization_timeout=5, retry_interval=0
    )
    failures = []
    worker.failed.connect(failures.append)
    worker.run()
    assert camera.attempts == 3
    assert failures == ["아직 준비되지 않음"]


def test_failed_preflight_can_be_retried_without_restarting_app(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])

    class FlakyPreflightCamera(MockCameraController):
        def __init__(self):
            super().__init__(tmp_path, 0)
            self.attempts = 0
            self.ready = False

        def preflight(self):
            self.attempts += 1
            if self.attempts == 1:
                raise CameraError("카메라 준비 실패")
            self.connect()
            self.ready = True

        def is_ready(self):
            return self.ready and self.is_connected()

        def disconnect(self):
            super().disconnect()
            self.ready = False

    camera = FlakyPreflightCamera()
    monkeypatch.setattr("ui.main_window.create_camera", lambda config: camera)
    window = MainWindow(replace(fast_config(tmp_path), camera_mode="real"))
    wait_until(app, lambda: not window._is_busy())
    assert window._camera_state is CameraState.ERROR
    assert not window.waiting_page.request_start()
    assert "카메라 준비 실패" in window.waiting_page.error_label.text()
    assert not window.waiting_page.camera_refresh_button.isHidden()
    app.processEvents()
    assert camera.attempts == 1  # ERROR does not automatically restart initialization.

    window.waiting_page.camera_refresh_button.click()
    wait_until(app, lambda: not window._is_busy())
    assert camera.attempts == 2
    assert window._camera_state is CameraState.READY
    assert window.waiting_page.request_start()
    close_test_window(window)


@pytest.mark.parametrize("layout_id", ["grid_2x2", "vertical_strip"])
def test_real_adapter_simulated_end_to_end(tmp_path, monkeypatch, layout_id):
    app = QApplication.instance() or QApplication([])
    executable = tmp_path / "CameraControlRemoteCmd.exe"
    executable.touch()
    fake = FakeRemote()
    monkeypatch.setattr("camera.digicam_controller.subprocess.run", fake)
    window = MainWindow(replace(
        fast_config(tmp_path),
        project_root=tmp_path,
        camera_mode="real",
        digicamcontrol_path=executable,
    ))
    window._confirm_print = lambda copies: True
    wait_until(app, lambda: not window._is_busy())
    assert not fake.downloads
    assert "set transfer Save_to_PC_and_camera" not in fake.commands
    assert "list session" not in fake.commands
    assert window.waiting_page.request_start()
    window.start_capture(layout_id)
    select_photos_and_finish(app, window)
    assert window._current_session is not None
    assert window._current_session.result_path.is_file()
    assert len(fake.downloads) == 4
    assert all(path.name == "capture.jpg" for path in fake.downloads)
    assert all(
        window._current_session.original_path(index).is_file()
        for index in range(1, 5)
    )
    assert all(path.is_file() for path in fake.downloads)
    window.start_print()
    wait_until(app, lambda: not window._is_busy())
    assert window.result_page.is_reprint
    window.return_home_after_result()
    assert window.stack.currentWidget() is window.waiting_page
    close_test_window(window)


def test_initial_af_starts_after_first_live_view_frame(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    executable = tmp_path / "CameraControlRemoteCmd.exe"
    executable.touch()
    fake = FakeRemote()
    monkeypatch.setattr("camera.digicam_controller.subprocess.run", fake)
    window = MainWindow(replace(
        fast_config(tmp_path), project_root=tmp_path, camera_mode="real",
        digicamcontrol_path=executable, camera_autofocus=True,
        live_view_enabled=True,
    ))
    # Simulate a running preview without opening digiCamControl's HTTP server.
    monkeypatch.setattr(window, "_start_live_view", lambda: setattr(window, "_live_view_showing", True))
    monkeypatch.setattr(window.shooting_page.preview, "set_live_view_frame", lambda _jpeg: None)
    wait_until(app, lambda: not window._is_busy())

    window.start_capture("grid_2x2")
    wait_until(app, lambda: window.stack.currentWidget() is window.shooting_page)
    assert window.shooting_page.countdown.text() == "·"
    assert window.shooting_page.message.text() == "초점을 맞추고 있어요"
    assert "do LiveView_Focus" not in fake.commands
    assert not fake.downloads

    window._on_live_view_frame(b"simulated frame")
    wait_until(app, lambda: window.stack.currentWidget() is window.photo_selection_page)
    assert fake.commands.count("do LiveView_Focus") == 1
    assert len(fake.downloads) == 4
    close_test_window(window)


def test_noaf_capture_does_not_wait_for_live_view_frame(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    executable = tmp_path / "CameraControlRemoteCmd.exe"
    executable.touch()
    fake = FakeRemote()
    monkeypatch.setattr("camera.digicam_controller.subprocess.run", fake)
    window = MainWindow(replace(
        fast_config(tmp_path), project_root=tmp_path, camera_mode="real",
        digicamcontrol_path=executable, camera_autofocus=False,
        live_view_enabled=True,
    ))
    monkeypatch.setattr(window, "_start_live_view", lambda: setattr(window, "_live_view_showing", True))
    wait_until(app, lambda: not window._is_busy())

    window.start_capture("grid_2x2")
    wait_until(app, lambda: window.stack.currentWidget() is window.photo_selection_page)
    assert "do LiveView_Focus" not in fake.commands
    assert len([command for command in fake.commands if command.startswith("capturenoaf ")]) == 4
    close_test_window(window)
