from __future__ import annotations

import io
import json
import logging
import os
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from core.config import load_config  # noqa: E402
from core.photo_uploader import DownloadInfo, HttpPhotoUploader, MockPhotoUploader, PhotoUploadError  # noqa: E402
from core.session import PhotoSession  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from workers.upload_worker import make_qr_png  # noqa: E402


def wait_until(app, predicate, timeout=4):
    started = time.monotonic()
    while not predicate():
        app.processEvents()
        if time.monotonic() - started > timeout:
            raise AssertionError("QR 작업 완료 대기 시간 초과")
        time.sleep(0.005)
    app.processEvents()


def make_window(tmp_path, *, enabled=True):
    root = Path(__file__).resolve().parents[1]
    config = load_config(root / "config/config.json", root, load_operator_settings=False)
    config = replace(
        config,
        camera_mode="mock",
        printer_mode="mock",
        qr_upload_enabled=enabled,
        qr_upload_endpoint="https://example.invalid/photo-upload",
        session_directory=tmp_path / "sessions",
        operator_settings_path=tmp_path / "operator.json",
        contact_database_path=tmp_path / "contacts.sqlite3",
    )
    return MainWindow(config)


def result_file(tmp_path, session_id):
    path = tmp_path / session_id / "result.jpg"
    path.parent.mkdir(parents=True)
    Image.new("RGB", (1200, 1800), "white").save(path)
    return path


def close_window(window):
    window._confirm_close = lambda: True
    assert window.close()


def test_mock_uploader_and_qr_contain_only_download_url(tmp_path):
    path = result_file(tmp_path, "one")
    uploader = MockPhotoUploader("https://example.invalid/signed?token=abc")
    info = uploader.upload(path)
    assert uploader.uploaded_paths == [path]
    assert info.download_url == "https://example.invalid/signed?token=abc"
    qr = make_qr_png(info.download_url)
    image = Image.open(io.BytesIO(qr))
    assert image.size[0] > 100
    assert image.size[1] > 100
    with Image.open(path) as original:
        assert original.size == (1200, 1800)
        assert original.getpixel((0, 0)) == (255, 255, 255)


def test_http_upload_contract_and_failure_is_sanitized(tmp_path, monkeypatch):
    path = result_file(tmp_path, "http")
    captured = {}

    class Response:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, *_):
            return json.dumps({
                "download_url": "https://example.invalid/signed?token=private",
                "expires_at": "2030-01-01T00:00:00Z",
                "object_id": "uuid",
            }).encode()

    def fake_open(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr("core.photo_uploader.urlopen", fake_open)
    uploader = HttpPhotoUploader("https://example.invalid/photo-upload", "device-secret")
    info = uploader.upload(path)
    assert info.object_id == "uuid"
    assert captured["request"].get_header("X-photobooth-key") == "device-secret"
    assert captured["request"].get_header("Content-type") == "image/jpeg"
    assert captured["timeout"] == 8

    def failed_open(*_args, **_kwargs):
        raise RuntimeError("device-secret https://example.invalid/signed?token=private")

    monkeypatch.setattr("core.photo_uploader.urlopen", failed_open)
    try:
        uploader.upload(path)
        assert False, "failure expected"
    except PhotoUploadError as error:
        assert str(error) == "RuntimeError"


def test_http_upload_rejects_bad_json_and_non_jpeg(tmp_path, monkeypatch):
    path = result_file(tmp_path, "bad-response")

    class Response:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def read(self, *_):
            return b"not json"

    monkeypatch.setattr("core.photo_uploader.urlopen", lambda *_args, **_kwargs: Response())
    uploader = HttpPhotoUploader("https://example.invalid/photo-upload", "key")
    with pytest.raises(PhotoUploadError):
        uploader.upload(path)
    path.write_bytes(b"not a JPEG")
    with pytest.raises(PhotoUploadError, match="image_size"):
        uploader.upload(path)


def test_result_shows_immediately_then_qr_from_worker(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("PHOTOBOOTH_DEVICE_KEY", "test-device-key")
    class SlowUploader(MockPhotoUploader):
        def upload(self, result_path):
            time.sleep(0.15)
            return super().upload(result_path)

    monkeypatch.setattr(
        "ui.main_window.HttpPhotoUploader",
        lambda *_args: SlowUploader(),
    )
    window = make_window(tmp_path)
    path = result_file(tmp_path, "one")
    before = path.read_bytes()
    window._current_session = PhotoSession("one", path.parent)
    window._show_result(path)
    assert window.stack.currentWidget() is window.result_page
    assert window.result_page._qr_state == "uploading"
    assert window.result_page.receive_button.text() == "사진 QR로 받기"
    window.result_page.receive_button.click()
    assert "준비하고 있습니다" in window.result_page.delivery_status.text()
    wait_until(app, lambda: not window._upload_jobs)
    assert window.result_page._qr_state == "ready"
    assert not window.result_page.qr_panel.isHidden()
    assert window.result_page.print_button.isEnabled()
    assert path.read_bytes() == before
    close_window(window)


def test_missing_key_keeps_print_enabled(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.delenv("PHOTOBOOTH_DEVICE_KEY", raising=False)
    window = make_window(tmp_path)
    path = result_file(tmp_path, "one")
    window._current_session = PhotoSession("one", path.parent)
    window._show_result(path)
    window.result_page.receive_button.click()
    assert "사용할 수 없습니다" in window.result_page.delivery_status.text()
    assert window.result_page.print_button.isEnabled()
    close_window(window)


def test_qr_generation_failure_does_not_affect_print(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("PHOTOBOOTH_DEVICE_KEY", "test-key")
    monkeypatch.setattr(
        "ui.main_window.HttpPhotoUploader",
        lambda *_args: MockPhotoUploader(),
    )
    monkeypatch.setattr(
        "workers.upload_worker.make_qr_png",
        lambda _url: (_ for _ in ()).throw(RuntimeError("qr failure")),
    )
    window = make_window(tmp_path)
    path = result_file(tmp_path, "qr-failed")
    before = path.read_bytes()
    window._current_session = PhotoSession("qr-failed", path.parent)
    window._show_result(path)
    window.result_page.receive_button.click()
    wait_until(app, lambda: not window._upload_jobs)
    assert window.result_page._qr_state == "unavailable"
    assert window.result_page.print_button.isEnabled()
    assert path.read_bytes() == before
    close_window(window)


def test_failed_upload_keeps_print_enabled(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    path = result_file(tmp_path, "failed")
    monkeypatch.setenv("PHOTOBOOTH_DEVICE_KEY", "test-key")
    class FailingUploader:
        def upload(self, _path):
            raise PhotoUploadError("HTTPError")

    monkeypatch.setattr("ui.main_window.HttpPhotoUploader", lambda *_args: FailingUploader())
    window = make_window(tmp_path)
    window._current_session = PhotoSession("failed", path.parent)
    window._show_result(path)
    window.result_page.receive_button.click()
    wait_until(app, lambda: not window._upload_jobs)
    assert "사용할 수 없습니다" in window.result_page.delivery_status.text()
    assert window.result_page.print_button.isEnabled()
    close_window(window)


def test_late_previous_session_result_is_ignored(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setenv("PHOTOBOOTH_DEVICE_KEY", "test-key")
    class SlowUploader(MockPhotoUploader):
        def upload(self, result_path):
            time.sleep(0.15)
            return super().upload(result_path)

    monkeypatch.setattr("ui.main_window.HttpPhotoUploader", lambda *_args: SlowUploader())
    window = make_window(tmp_path)
    old_path = result_file(tmp_path, "old")
    window._current_session = PhotoSession("old", old_path.parent)
    window._show_result(old_path)
    window.return_home_after_result()
    new_path = result_file(tmp_path, "new")
    window._current_session = PhotoSession("new", new_path.parent)
    window._show_result(new_path)
    window._on_upload_completed("old", DownloadInfo(
        "https://example.invalid/old", datetime.now(), "old"
    ), make_qr_png("https://example.invalid/old"))
    assert window.result_page._qr_state == "uploading"
    wait_until(app, lambda: not window._upload_jobs)
    assert window.result_page._qr_state == "ready"
    close_window(window)


def test_upload_log_never_contains_url_or_key(tmp_path, monkeypatch, caplog):
    app = QApplication.instance() or QApplication([])
    secret = "secret-device-key"
    signed = "https://example.invalid/signed?token=secret-link"
    monkeypatch.setenv("PHOTOBOOTH_DEVICE_KEY", secret)
    monkeypatch.setattr(
        "ui.main_window.HttpPhotoUploader",
        lambda *_args: MockPhotoUploader(signed),
    )
    window = make_window(tmp_path)
    path = result_file(tmp_path, "one")
    window._current_session = PhotoSession("one", path.parent)
    with caplog.at_level(logging.INFO):
        window._show_result(path)
        wait_until(app, lambda: not window._upload_jobs)
    assert secret not in caplog.text
    assert signed not in caplog.text
    close_window(window)
