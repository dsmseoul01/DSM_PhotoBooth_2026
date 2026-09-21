from dataclasses import replace
import json
import logging
from pathlib import Path
import subprocess
import threading
import time

from PIL import Image
import pytest
from PySide6.QtCore import Qt

from camera.base import CameraError
from camera.digicam_controller import DigiCamControlCameraController
from photo.validation import validate_jpeg
from camera.factory import create_camera
from camera.mock_controller import MockCameraController
from core.config import load_config
from core.session import SessionManager
from workers.capture_worker import CaptureWorker


class FakeRemote:
    def __init__(self):
        self.commands = []
        self.responses = {
            "list cameras": ["12345"], "get camera": "12345",
            "get property.devicename": "Canon EOS 80D",
            "get lastcaptured": "?", "get compressionsetting": "Large Fine JPEG",
            "get transfer": "Save to PC and camera",
        }
        self.capture_mode = "jpeg"
        self.keep_transfer_setting = False
        self.downloads = []
        self.failure = None

    def __call__(self, args, **kwargs):
        assert kwargs["shell"] is False
        assert kwargs["timeout"] > 0
        assert args[1] == "/c" and len(args) == 3
        command = args[2]
        self.commands.append(command)
        if self.failure:
            raise self.failure
        if command.startswith("set transfer ") and not self.keep_transfer_setting:
            transfer = command.removeprefix("set transfer ").replace("_", " ")
            self.responses["get transfer"] = transfer
        if command.startswith("set camera "):
            self.responses["get camera"] = command.removeprefix("set camera ")
        if command.startswith(("capture ", "capturenoaf ")):
            path = Path(command.split(" ", 1)[1])
            self.downloads.append(path)
            if self.capture_mode == "timeout":
                raise subprocess.TimeoutExpired(args, kwargs["timeout"])
            if self.capture_mode == "explicit_error":
                return subprocess.CompletedProcess(
                    args, 0, ":;response:error;message:camera is busy;", ""
                )
            if self.capture_mode == "jpeg":
                Image.new("RGB", (90, 60), "blue").save(path)
            if self.capture_mode == "broken":
                path.write_bytes(b"not a jpeg")
            if self.capture_mode == "png":
                Image.new("RGB", (90, 60)).save(path, format="PNG")
        response = self.responses.get(command)
        if callable(response):
            response = response()
        return subprocess.CompletedProcess(args, 0,
            "digiCamControl remote command line utility (test) running\n"
            + ":;response:" + json.dumps(response) + ";\n", "")


@pytest.fixture
def remote(tmp_path, monkeypatch):
    executable = tmp_path / "digiCamControl" / "CameraControlRemoteCmd.exe"
    executable.parent.mkdir()
    executable.touch()
    fake = FakeRemote()
    monkeypatch.setattr("camera.digicam_controller.subprocess.run", fake)
    identity = [(101,)]
    camera = DigiCamControlCameraController(
        executable,
        file_timeout=0.6,
        recovery_timeout=0.25,
        preflight_timeout=0.25,
        preflight_directory=tmp_path / "preflight",
        process_identity_provider=lambda: identity[0],
    )
    camera._test_process_identity = identity
    return camera, fake


def config():
    root = Path(__file__).resolve().parents[1]
    return load_config(root / "config/config.json", root, load_operator_settings=False)


def test_factory_never_silently_falls_back():
    base = config()
    assert isinstance(
        create_camera(replace(base, camera_mode="mock")), MockCameraController
    )
    real = create_camera(replace(base, camera_mode="real"))
    assert isinstance(real, DigiCamControlCameraController)
    assert real.transfer_mode == base.camera_transfer_mode
    assert not real.is_connected()
    with pytest.raises(ValueError):
        create_camera(replace(base, camera_mode="invalid"))


def test_legacy_real_config_and_camera_timeout_validation(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"mock_camera": False, "layout": {
        "photo_slots": [[10, 10 + i * 110, 100, 100] for i in range(4)]
    }}), encoding="utf-8")
    loaded = load_config(path, tmp_path, load_operator_settings=False)
    assert loaded.camera_mode == "real"
    assert loaded.camera_transfer_mode == "pc_and_camera"
    assert loaded.camera_capture_timeout_seconds == 20
    path.write_text(json.dumps({"camera_file_timeout_seconds": 0}), encoding="utf-8")
    with pytest.raises(ValueError, match="camera_file_timeout_seconds"):
        load_config(path, tmp_path, load_operator_settings=False)


def test_camera_transfer_mode_config_validation(tmp_path):
    path = tmp_path / "config.json"
    layout = {"photo_slots": [[10, 10 + i * 110, 100, 100] for i in range(4)]}
    path.write_text(json.dumps({"layout": layout, "camera_transfer_mode": "pc_only"}), encoding="utf-8")
    assert load_config(path, tmp_path, load_operator_settings=False).camera_transfer_mode == "pc_only"
    path.write_text(json.dumps({"layout": layout, "camera_transfer_mode": "sd_only"}), encoding="utf-8")
    with pytest.raises(ValueError, match="camera_transfer_mode"):
        load_config(path, tmp_path, load_operator_settings=False)


def test_missing_executable_is_actionable(tmp_path):
    camera = DigiCamControlCameraController(tmp_path / "missing.exe")
    with pytest.raises(CameraError, match="digicamcontrol_path"):
        camera.connect()
    assert not camera.is_connected()


def test_remote_protocol_error_even_with_exit_zero(remote, monkeypatch):
    camera, fake = remote
    monkeypatch.setattr("camera.digicam_controller.subprocess.run",
        lambda *a, **kw: subprocess.CompletedProcess(a, 0,
            ":;response:error;message:no camera is connected", ""))
    with pytest.raises(CameraError, match="EOS Utility"):
        camera.connect()


@pytest.mark.parametrize("response", ["garbled", ":;response:not-json;"])
def test_malformed_remote_response(remote, monkeypatch, response):
    camera, fake = remote
    monkeypatch.setattr("camera.digicam_controller.subprocess.run",
        lambda *a, **kw: subprocess.CompletedProcess(a, 0, response, ""))
    with pytest.raises(CameraError):
        camera.connect()


def test_connection_timeout_and_os_error(remote):
    camera, fake = remote
    for error in [subprocess.TimeoutExpired("remote", 20), OSError("busy")]:
        fake.failure = error
        with pytest.raises(CameraError, match="EOS Utility"):
            camera.connect()
        assert not camera.is_connected()


def test_disconnect_and_multiple_cameras(remote):
    camera, fake = remote
    camera.connect()
    assert camera.is_connected() and camera.model_name == "Canon EOS 80D"
    fake.responses["list cameras"] = []
    with pytest.raises(CameraError, match="연결된 카메라") as error:
        camera.connect()
    assert "digiCamControl을 실행" in str(error.value)
    assert "카메라 다시 확인" in str(error.value)
    assert "시험 촬영을 한 장" not in str(error.value)
    assert not camera.is_connected()
    fake.responses["list cameras"] = ["12345", "67890"]
    with pytest.raises(CameraError, match="여러 카메라"):
        camera.connect()
    camera.serial = "12345"
    camera.connect()
    assert "set camera 12345" in fake.commands
    camera.disconnect()
    assert not camera.is_connected()


def test_connect_ignores_wpd_webcam_and_directshow_entries(remote):
    camera, fake = remote
    fake.responses["list cameras"] = [
        "12345",
        "5&4c2a947&0&1",
        "@device:sw:{VIDEO-INPUT}",
        "@device:pnp:\\\\?\\usb#vid_30c9&pid_0084&mi_00",
    ]
    fake.responses["get camera"] = "12345"

    camera.connect()

    assert camera.is_connected()
    assert camera.connected_serial == "12345"
    assert camera.model_name == "Canon EOS 80D"
    assert not any(command.startswith("set camera ") for command in fake.commands)


def test_connect_rejects_camera_list_without_eos_sdk_serial(remote):
    camera, fake = remote
    fake.responses["list cameras"] = [
        "5&4c2a947&0&1",
        "@device:sw:{VIDEO-INPUT}",
        "@device:pnp:\\\\?\\usb#vid_30c9&pid_0084&mi_00",
    ]
    fake.responses["get camera"] = "@device:sw:{VIDEO-INPUT}"

    with pytest.raises(CameraError, match="Canon EOS"):
        camera.connect()
    assert not camera.is_connected()


def test_explicit_serial_still_selects_requested_eos_among_extra_devices(remote):
    camera, fake = remote
    fake.responses["list cameras"] = [
        "12345",
        "67890",
        "5&4c2a947&0&1",
        "@device:pnp:\\\\?\\usb#vid_30c9&pid_0084&mi_00",
    ]
    fake.responses["get camera"] = "67890"
    camera.serial = "12345"

    camera.connect()

    assert camera.connected_serial == "12345"
    assert "set camera 12345" in fake.commands


def test_preflight_before_shutter_enforces_pc_download_and_jpeg(remote):
    camera, fake = remote
    camera.preflight()
    assert camera.is_ready()
    assert "set transfer Save_to_PC_and_camera" in fake.commands
    assert any("session.downloadthumbonly false" in c for c in fake.commands)
    assert any(command.startswith("set session.folder ") for command in fake.commands)
    assert "set session.filenametemplate dsm_preflight" in fake.commands
    assert "list session" in fake.commands
    assert not any(c.startswith("capture ") for c in fake.commands)
    fake.responses["get compressionsetting"] = "RAW + JPEG"
    with pytest.raises(CameraError, match="JPEG 단독"):
        camera.prepare_capture()
    fake.responses["get lastcaptured"] = "-"
    with pytest.raises(CameraError, match="전송 중"):
        camera.prepare_capture()


def test_pc_only_preflight_verifies_transfer_and_keeps_pc_original(remote, tmp_path):
    camera, fake = remote
    camera.transfer_mode = "pc_only"
    camera.preflight()
    assert camera.is_ready()
    assert "set transfer Save_to_PC_only" in fake.commands
    assert fake.responses["get transfer"] == "Save to PC only"
    assert not fake.downloads
    target = tmp_path / "session" / "original_01.jpg"
    assert camera.capture(target) == target
    validate_jpeg(target)


def test_transfer_mode_mismatch_blocks_capture(remote, tmp_path):
    camera, fake = remote
    camera.transfer_mode = "pc_only"
    fake.keep_transfer_setting = True
    with pytest.raises(CameraError, match="저장 방식"):
        camera.preflight()
    assert not camera.is_ready()
    assert not fake.downloads
    with pytest.raises(CameraError, match="촬영 준비"):
        camera.capture(tmp_path / "original_01.jpg")


def test_preflight_waits_for_dcc_idle_state_without_firing_shutter(remote):
    camera, fake = remote
    camera.preflight_timeout = 1
    states = iter(["-", "-", "?"])
    fake.responses["get lastcaptured"] = lambda: next(states)
    camera.preflight()
    assert camera.is_ready()
    assert fake.commands.count("get lastcaptured") == 3
    assert not fake.downloads


def test_preflight_busy_timeout_is_recoverable_and_never_fires_shutter(remote):
    camera, fake = remote
    fake.responses["get lastcaptured"] = "-"
    with pytest.raises(CameraError, match="카메라 다시 확인"):
        camera.preflight()
    assert not camera.is_ready()
    assert not fake.downloads

    fake.responses["get lastcaptured"] = "?"
    camera.preflight()
    assert camera.is_ready()


def test_lightweight_readiness_does_not_mutate_capture_settings_or_fire(remote, tmp_path):
    camera, fake = remote
    camera.check_ready()

    assert camera.is_ready()
    assert not fake.downloads
    assert "set transfer Save_to_PC_and_camera" not in fake.commands
    assert not any(command.startswith("set session.") for command in fake.commands)
    assert "list session" not in fake.commands
    with pytest.raises(CameraError, match="촬영 준비"):
        camera.capture(tmp_path / "must_not_capture.jpg")
    assert not fake.downloads


@pytest.mark.parametrize("autofocus", [True, False])
def test_capture_command_unicode_spaces_and_exact_jpeg(remote, tmp_path, autofocus):
    camera, fake = remote
    camera.autofocus = autofocus
    camera.prepare_capture()
    target = tmp_path / "촬영 세션" / "original_01.jpg"
    assert camera.capture(target) == target
    validate_jpeg(target)
    assert fake.downloads[0].read_bytes() == target.read_bytes()
    assert fake.downloads[0].parent.parent.name == "camera_downloads"
    prefix = "capture " if autofocus else "capturenoaf "
    assert fake.commands[-1] == prefix + str(fake.downloads[0])
    before = target.read_bytes()
    with pytest.raises(CameraError, match="덮어쓸"):
        camera.capture(target)
    assert target.read_bytes() == before


def test_capture_timing_log_contains_all_diagnostic_milestones(
    remote, tmp_path, caplog
):
    camera, _ = remote
    camera.autofocus = False
    camera.prepare_capture()
    target = tmp_path / "session_20260919" / "original_02.jpg"

    with caplog.at_level(logging.INFO, logger="dsm_photo_booth"):
        camera.capture(target)

    timeline = next(
        record.message for record in caplog.records
        if record.message.startswith("capture_timeline:")
    )
    summary = next(
        record.message for record in caplog.records
        if record.message.startswith("capture_timing:")
    )
    for field in (
        "request_started=", "remote_process_start=", "remote_return=",
        "file_first_detected=", "file_stable=", "jpeg_validated=",
        "original_committed=",
    ):
        assert field in timeline
    for field in (
        "remote=", "lock_wait=", "subprocess=", "response_parse=",
        "first_file=", "stable=", "file_wait=", "validation=",
        "finalize=", "total=",
    ):
        assert field in summary
    assert "command=capturenoaf" in timeline
    assert "session=session_20260919" in timeline
    assert "cut=02" in timeline
    assert "attempt=" in timeline


@pytest.mark.parametrize("mode", ["timeout", "missing", "broken", "png"])
def test_failed_capture_preserves_files_and_blocks_automatic_retry(remote, tmp_path, mode):
    camera, fake = remote
    camera.file_timeout = 0.5
    camera.prepare_capture()
    old_file = tmp_path / "old.jpg"
    Image.new("RGB", (20, 20)).save(old_file)
    fake.capture_mode = mode
    target = tmp_path / "original_01.jpg"
    with pytest.raises(CameraError, match="다시 시도"):
        camera.capture(target)
    assert not target.exists()
    assert old_file.exists()
    attempts = len(fake.downloads)
    with pytest.raises(CameraError):
        camera.capture(target)
    assert len(fake.downloads) == attempts
    # Explicit reconnect after operator recovery permits a NEW attempt path.
    camera.reconnect()
    fake.capture_mode = "jpeg"
    camera.prepare_capture()
    camera.capture(target)
    assert fake.downloads[-1] != fake.downloads[0]


def test_waits_for_partial_file_to_finish(remote, tmp_path):
    camera, fake = remote
    path = tmp_path / "partial.jpg"
    path.write_bytes(b"partial")
    camera.file_timeout = 2
    thread = threading.Thread(target=lambda: (
        time.sleep(0.2), Image.new("RGB", (50, 50)).save(path)))
    thread.start()
    try:
        camera._wait_for_file(path)
        validate_jpeg(path)
    finally:
        thread.join()


def test_worker_resume_keeps_originals_and_countdowns(tmp_path):
    base = replace(config(), first_countdown_seconds=2, countdown_seconds=1,
                   countdown_interval_ms=1, mock_capture_delay_ms=0)
    session = SessionManager(tmp_path / "sessions").create()
    camera = MockCameraController(tmp_path / "empty", 0)
    camera.connect()
    original = camera.capture(session.original_path(1))
    before = original.read_bytes()
    worker = CaptureWorker(base, camera, None, session, "grid_2x2", resume=True)
    events, selected, failed = [], [], []
    worker.countdown_changed.connect(lambda value, index, total: events.append((value, index)))
    worker.selection_required.connect(selected.append)
    worker.failed.connect(failed.append)
    worker.run()
    assert not failed
    assert original.read_bytes() == before
    assert len(selected[0]) == 4
    assert events == [(1, 2), (0, 2), (1, 3), (0, 3), (1, 4), (0, 4)]


def test_real_live_view_is_safe_noop(remote):
    camera, fake = remote
    camera.start_live_view()
    camera.stop_live_view()
    assert not camera.is_live_view_active()
    assert fake.commands == []


def test_explicit_capture_error_recovers_without_restarting_dcc(remote, tmp_path):
    camera, fake = remote
    camera.prepare_capture()
    fake.capture_mode = "explicit_error"
    with pytest.raises(CameraError, match="카메라 연결을 확인"):
        camera.capture(tmp_path / "original_01.jpg")
    fake.responses["get lastcaptured"] = "-"  # stale marker left by DCC
    camera.reconnect()
    camera.prepare_capture()  # stale '-' is ignored once after explicit error
    fake.capture_mode = "jpeg"
    camera.capture(tmp_path / "original_01.jpg")


def test_ambiguous_timeout_requires_idle_or_new_dcc_process(remote, tmp_path):
    camera, fake = remote
    camera.prepare_capture()
    fake.capture_mode = "timeout"
    with pytest.raises(CameraError, match="완전히 재시작"):
        camera.capture(tmp_path / "original_01.jpg")
    fake.responses["get lastcaptured"] = "-"
    with pytest.raises(CameraError, match="복구하지 못했습니다"):
        camera.reconnect()

    # A new CameraControl.exe PID proves that the timed-out DCC command died.
    camera._test_process_identity[0] = (202,)
    camera.reconnect()
    camera.prepare_capture()
    fake.capture_mode = "jpeg"
    camera.capture(tmp_path / "original_01.jpg")


def test_new_session_recovers_after_ambiguous_command_has_finished(remote, tmp_path):
    camera, fake = remote
    camera.prepare_capture()
    fake.capture_mode = "timeout"
    with pytest.raises(CameraError, match="완전히 재시작"):
        camera.capture(tmp_path / "original_01.jpg")

    # Starting a new session must not remain permanently blocked once DCC
    # itself reports that the earlier command is no longer in progress.
    fake.responses["get lastcaptured"] = "C:/dcc/finished.jpg"
    camera.connect()
    camera.prepare_capture()
    fake.capture_mode = "jpeg"
    camera.capture(tmp_path / "original_01.jpg")


def test_capture_worker_prepares_real_camera_only_once_per_session(
    remote, tmp_path
):
    camera, fake = remote
    base = replace(
        config(),
        camera_mode="real",
        first_countdown_seconds=0,
        countdown_seconds=0,
        countdown_interval_ms=1,
        capture_count=4,
    )
    session = SessionManager(tmp_path / "sessions").create()
    worker = CaptureWorker(base, camera, None, session, "grid_2x2")
    failures = []
    worker.failed.connect(failures.append)
    worker.run()
    assert not failures
    assert len([command for command in fake.commands if command == "list cameras"]) == 1
    assert len([
        command for command in fake.commands
        if command.startswith("set session.useoriginalfilename")
    ]) == 1
    assert len(fake.downloads) == 4


def test_capture_worker_waits_for_screen_after_preflight(remote, tmp_path):
    camera, fake = remote
    base = replace(
        config(), camera_mode="real", first_countdown_seconds=0,
        countdown_seconds=0, countdown_interval_ms=1, capture_count=4,
    )
    session = SessionManager(tmp_path / "sessions").create()
    worker = CaptureWorker(
        base, camera, None, session, "grid_2x2",
        wait_for_shooting_screen=True,
    )
    prepared = threading.Event()
    countdowns = []
    failures = []
    worker.prepared.connect(prepared.set, Qt.ConnectionType.DirectConnection)
    worker.countdown_changed.connect(
        lambda *values: countdowns.append(values), Qt.ConnectionType.DirectConnection
    )
    worker.failed.connect(failures.append, Qt.ConnectionType.DirectConnection)
    thread = threading.Thread(target=worker.run)
    thread.start()
    try:
        assert prepared.wait(5)
        assert not countdowns
        assert not fake.downloads
        assert "set transfer Save_to_PC_and_camera" in fake.commands
        worker.acknowledge_shooting_screen()
        thread.join(5)
        assert not thread.is_alive()
        assert not failures
        assert countdowns[0][0] == 0
        assert len(fake.downloads) == 4
    finally:
        worker.acknowledge_shooting_screen()
        thread.join(5)


def test_initial_live_view_af_waits_for_frame_and_runs_once(remote, tmp_path):
    camera, fake = remote
    base = replace(
        config(), camera_mode="real", camera_autofocus=True,
        live_view_enabled=True, first_countdown_seconds=0,
        countdown_seconds=0, countdown_interval_ms=1, capture_count=4,
    )
    session = SessionManager(tmp_path / "sessions").create()
    worker = CaptureWorker(
        base, camera, None, session, "grid_2x2",
        wait_for_shooting_screen=True, initial_live_view_af=True,
    )
    worker.INITIAL_AF_SETTLE_SECONDS = 0
    prepared = threading.Event()
    countdowns = []
    failures = []
    worker.prepared.connect(prepared.set, Qt.ConnectionType.DirectConnection)
    worker.countdown_changed.connect(
        lambda *values: countdowns.append(values), Qt.ConnectionType.DirectConnection
    )
    worker.failed.connect(failures.append, Qt.ConnectionType.DirectConnection)
    thread = threading.Thread(target=worker.run)
    thread.start()
    try:
        assert prepared.wait(5)
        worker.acknowledge_shooting_screen()
        assert not countdowns
        assert "do LiveView_Focus" not in fake.commands
        worker.notify_live_view_frame()
        thread.join(5)
        assert not thread.is_alive()
        assert not failures
        assert len(countdowns) == 4
        assert fake.commands.count("do LiveView_Focus") == 1
        focus_index = fake.commands.index("do LiveView_Focus")
        capture_indices = [
            i for i, command in enumerate(fake.commands)
            if command.startswith("capture ")
        ]
        assert len(capture_indices) == 4
        assert focus_index < capture_indices[0]
    finally:
        if thread.is_alive():
            worker.cancel()
        thread.join(5)


def test_initial_live_view_af_failure_does_not_block_capture(remote, tmp_path, monkeypatch, caplog):
    camera, fake = remote
    base = replace(
        config(), camera_mode="real", camera_autofocus=True,
        live_view_enabled=True, first_countdown_seconds=0,
        countdown_seconds=0, countdown_interval_ms=1, capture_count=4,
    )
    session = SessionManager(tmp_path / "sessions").create()
    worker = CaptureWorker(
        base, camera, None, session, "grid_2x2", initial_live_view_af=True,
    )
    worker.INITIAL_AF_SETTLE_SECONDS = 0
    monkeypatch.setattr(camera, "focus_live_view_once", lambda: (_ for _ in ()).throw(CameraError("AF failed")))
    worker.notify_live_view_frame()
    failures = []
    worker.failed.connect(failures.append, Qt.ConnectionType.DirectConnection)

    with caplog.at_level("INFO", logger="dsm_photo_booth"):
        worker.run()

    assert not failures
    assert "Initial Live View AF failed" in caplog.text
    assert len([command for command in fake.commands if command.startswith("capture ")]) == 4


def test_initial_live_view_af_skips_when_preview_has_no_frame(remote, tmp_path, caplog):
    camera, fake = remote
    base = replace(
        config(), camera_mode="real", camera_autofocus=True,
        live_view_enabled=True, first_countdown_seconds=0,
        countdown_seconds=0, countdown_interval_ms=1, capture_count=4,
    )
    session = SessionManager(tmp_path / "sessions").create()
    worker = CaptureWorker(
        base, camera, None, session, "grid_2x2", initial_live_view_af=True,
    )
    worker.INITIAL_LIVE_VIEW_FRAME_TIMEOUT_SECONDS = 0.01
    failures = []
    worker.failed.connect(failures.append, Qt.ConnectionType.DirectConnection)

    with caplog.at_level("INFO", logger="dsm_photo_booth"):
        worker.run()

    assert not failures
    assert "Initial Live View AF skipped" in caplog.text
    assert "do LiveView_Focus" not in fake.commands
    assert len([command for command in fake.commands if command.startswith("capture ")]) == 4


def test_initial_live_view_af_remote_failure_preserves_capture_attempt(remote, tmp_path, monkeypatch):
    camera, fake = remote
    camera.prepare_capture()
    original_run = fake.__call__

    def reject_focus(args, **kwargs):
        if args[2] == "do LiveView_Focus":
            fake.commands.append(args[2])
            return subprocess.CompletedProcess(
                args, 0, ":;response:error;message:AF failed;", ""
            )
        return original_run(args, **kwargs)

    monkeypatch.setattr("camera.digicam_controller.subprocess.run", reject_focus)
    with pytest.raises(CameraError):
        camera.focus_live_view_once()
    assert camera.is_connected()
    target = tmp_path / "original_01.jpg"
    camera.capture(target)
    assert validate_jpeg(target) is None
    assert fake.commands.count("do LiveView_Focus") == 1
