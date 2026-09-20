from __future__ import annotations

from pathlib import Path

import pytest

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

from camera.mock_controller import MockCameraController
from ui.shooting_page import AspectRatioPreview
from workers.live_view_worker import LiveViewWorker


def jpeg_bytes() -> bytes:
    image = QImage(16, 12, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    data = QByteArray()
    buffer = QBuffer(data)
    assert buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "JPEG")
    buffer.close()
    return bytes(data)


class FakeResponse:
    status = 200

    def __init__(self, payload: bytes, content_type: str) -> None:
        self.payload = payload
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, limit: int) -> bytes:
        return self.payload[:limit]


class FakeOpener:
    def __init__(self, fail_on: str = "") -> None:
        self.fail_on = fail_on
        self.paths: list[str] = []
        self.stop_after_failures = 0
        self.worker: LiveViewWorker | None = None
        self.failures = 0
        self.command_payload = b"OK"
        self.frame_payload = jpeg_bytes()

    def open(self, request, timeout: float):
        assert timeout <= 0.75
        path = request.full_url
        self.paths.append(path)
        if self.fail_on and self.fail_on in path:
            self.failures += 1
            if self.stop_after_failures and self.failures >= self.stop_after_failures:
                assert self.worker is not None
                self.worker.stop()
            raise OSError("test failure")
        if path.endswith("/liveview.jpg"):
            return FakeResponse(self.frame_payload, "image/jpg;charset=utf-8")
        return FakeResponse(self.command_payload, "text/html;charset=utf-8")


class FlakyStartOpener(FakeOpener):
    def __init__(self, start_failures: int) -> None:
        super().__init__()
        self.start_failures = start_failures

    def open(self, request, timeout: float):
        if "LiveViewWnd_Show" in request.full_url and self.start_failures:
            self.start_failures -= 1
            self.paths.append(request.full_url)
            raise TimeoutError("start timed out")
        return super().open(request, timeout)


def test_live_view_worker_starts_reads_and_stops() -> None:
    hidden: list[bool] = []
    worker = LiveViewWorker(interval_ms=1, window_hider=lambda: hidden.append(True) or "hidden")
    opener = FakeOpener()
    worker._opener = opener
    frames: list[bytes] = []
    finished: list[bool] = []
    worker.frame_received.connect(lambda data: (frames.append(data), worker.stop()))
    worker.finished.connect(lambda: finished.append(True))
    worker.run()
    assert len(frames) == 1
    assert hidden == [True]
    assert finished == [True]
    assert [path.rsplit("/", 1)[-1] for path in opener.paths] == [
        "?CMD=LiveViewWnd_Show", "liveview.jpg", "?CMD=LiveViewWnd_Hide"
    ]


def test_live_view_start_timeout_retries_once_then_recovers(caplog) -> None:
    worker = LiveViewWorker(interval_ms=1, window_hider=lambda: "hidden")
    opener = FlakyStartOpener(start_failures=1)
    worker._opener = opener
    frames: list[bytes] = []
    warnings: list[str] = []
    worker.frame_received.connect(lambda frame: (frames.append(frame), worker.stop()))
    worker.warning.connect(warnings.append)

    with caplog.at_level("INFO", logger="dsm_photo_booth"):
        worker.run()

    assert frames == [opener.frame_payload]
    assert not warnings
    assert [path.rsplit("/", 1)[-1] for path in opener.paths] == [
        "?CMD=LiveViewWnd_Show", "?CMD=LiveViewWnd_Show",
        "liveview.jpg", "?CMD=LiveViewWnd_Hide",
    ]
    assert "LiveView first start failed" in caplog.text
    assert "LiveView start retry beginning" in caplog.text
    assert "LiveView start retry succeeded" in caplog.text


def test_live_view_start_timeout_retries_only_once_then_gives_up(caplog) -> None:
    worker = LiveViewWorker(interval_ms=1, window_hider=lambda: "hidden")
    opener = FlakyStartOpener(start_failures=2)
    worker._opener = opener
    warnings: list[str] = []
    worker.warning.connect(warnings.append)

    with caplog.at_level("INFO", logger="dsm_photo_booth"):
        worker.run()

    assert len(warnings) == 1
    assert [path.rsplit("/", 1)[-1] for path in opener.paths] == [
        "?CMD=LiveViewWnd_Show", "?CMD=LiveViewWnd_Show",
    ]
    assert "LiveView start retry failed" in caplog.text
    assert all("capture" not in path.lower() for path in opener.paths)


def test_live_view_start_http_503_retries_once() -> None:
    class HttpUnavailableOpener(FakeOpener):
        def __init__(self) -> None:
            super().__init__()
            self.fail_first_start = True

        def open(self, request, timeout: float):
            if "LiveViewWnd_Show" in request.full_url and self.fail_first_start:
                self.fail_first_start = False
                self.paths.append(request.full_url)
                response = FakeResponse(b"busy", "text/html")
                response.status = 503
                return response
            return super().open(request, timeout)

    worker = LiveViewWorker(interval_ms=1, window_hider=lambda: "hidden")
    opener = HttpUnavailableOpener()
    worker._opener = opener
    frames: list[bytes] = []
    worker.frame_received.connect(lambda frame: (frames.append(frame), worker.stop()))
    worker.run()
    assert frames == [opener.frame_payload]
    assert sum("LiveViewWnd_Show" in path for path in opener.paths) == 2


def test_live_view_accepts_realistic_html_command_response() -> None:
    worker = LiveViewWorker(interval_ms=1, window_hider=lambda: "hidden")
    opener = FakeOpener()
    opener.command_payload = b"<html>" + b"x" * 4875 + b"</html>"
    worker._opener = opener
    frames: list[bytes] = []
    worker.frame_received.connect(lambda data: (frames.append(data), worker.stop()))
    worker.run()
    assert len(opener.command_payload) > 4096
    assert frames == [opener.frame_payload]


def test_live_view_start_failure_does_not_raise_or_issue_capture() -> None:
    worker = LiveViewWorker(interval_ms=1, window_hider=lambda: "hidden")
    opener = FakeOpener(fail_on="LiveViewWnd_Show")
    worker._opener = opener
    warnings: list[str] = []
    finished: list[bool] = []
    worker.warning.connect(warnings.append)
    worker.finished.connect(lambda: finished.append(True))
    worker.run()
    assert len(warnings) == 1
    assert finished == [True]
    assert len(opener.paths) == 1
    assert "capture" not in opener.paths[0].lower()


def test_live_view_frame_failure_stops_without_capture_command() -> None:
    worker = LiveViewWorker(interval_ms=1, window_hider=lambda: "hidden")
    opener = FakeOpener(fail_on="liveview.jpg")
    opener.stop_after_failures = 6
    opener.worker = worker
    worker._opener = opener
    warnings: list[str] = []
    worker.warning.connect(warnings.append)
    worker.run()
    assert len(warnings) == 1
    assert sum(path.endswith("/liveview.jpg") for path in opener.paths) == 6
    assert opener.paths[-1].endswith("LiveViewWnd_Hide")
    assert all("capture" not in path.lower() for path in opener.paths)


def test_window_hide_failure_stops_preview_without_capture() -> None:
    def fail_hide() -> str:
        raise OSError("window not found")

    worker = LiveViewWorker(interval_ms=1, window_hider=fail_hide)
    opener = FakeOpener()
    worker._opener = opener
    warnings: list[str] = []
    worker.warning.connect(warnings.append)
    worker.run()
    assert len(warnings) == 1
    assert [path.rsplit("/", 1)[-1] for path in opener.paths] == [
        "?CMD=LiveViewWnd_Show", "?CMD=LiveViewWnd_Hide"
    ]


def test_mock_capture_survives_live_view_failure(tmp_path: Path) -> None:
    camera = MockCameraController(tmp_path, 0)
    camera.connect()
    camera.start_live_view()
    camera.stop_live_view()
    saved = camera.capture(tmp_path / "original_01.jpg")
    assert saved.is_file()


def test_preview_retains_source_ratio() -> None:
    app = QApplication.instance() or QApplication([])
    preview = AspectRatioPreview()
    preview.resize(700, 500)
    image = QImage(640, 480, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    data = QByteArray()
    buffer = QBuffer(data)
    assert buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "JPEG")
    buffer.close()
    preview.set_live_view_frame(bytes(data))
    app.processEvents()
    pixmap = preview.label.pixmap()
    assert pixmap is not None and not pixmap.isNull()
    assert abs(pixmap.width() / pixmap.height() - 4 / 3) < 0.01
    preview.clear_live_view()
    assert preview.label.text() == "CAMERA PREVIEW"


def test_preview_mirror_only_changes_display_not_jpeg(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    image = QImage(80, 40, QImage.Format.Format_RGB32)
    image.fill(QColor("red"))
    for x in range(40, 80):
        for y in range(40):
            image.setPixelColor(x, y, QColor("blue"))
    original = tmp_path / "original_01.jpg"
    assert image.save(str(original), "JPEG", 100)
    jpeg = original.read_bytes()

    for mirror in (True, False):
        preview = AspectRatioPreview(live_view_mirror=mirror)
        preview.resize(700, 500)
        preview.set_live_view_frame(jpeg)
        app.processEvents()
        displayed = preview._live_pixmap
        assert displayed is not None
        left = displayed.toImage().pixelColor(10, 20)
        right = displayed.toImage().pixelColor(70, 20)
        assert (left.blue() > left.red()) is mirror
        assert (right.red() > right.blue()) is mirror
        assert original.read_bytes() == jpeg


@pytest.mark.parametrize(
    ("slot_size", "expected_size", "expected_aspect"),
    [
        ((520, 720), (455, 630), (13, 18)),
        ((500, 350), (910, 637), (10, 7)),
    ],
)
def test_live_view_center_crop_preserves_layout_aspect_and_mirror(
    slot_size: tuple[int, int],
    expected_size: tuple[int, int],
    expected_aspect: tuple[int, int],
) -> None:
    app = QApplication.instance() or QApplication([])
    source = QImage(960, 640, QImage.Format.Format_RGB32)
    source.fill(QColor("green"))
    painter = QPainter(source)
    painter.fillRect(0, 0, 240, 640, QColor("red"))
    painter.fillRect(720, 0, 240, 640, QColor("blue"))
    painter.end()
    encoded = QByteArray()
    buffer = QBuffer(encoded)
    assert buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert source.save(buffer, "JPEG", 100)
    buffer.close()
    jpeg = bytes(encoded)

    preview = AspectRatioPreview(live_view_mirror=False)
    preview.resize(700, 500)
    preview.set_crop_aspect(*slot_size)
    preview.set_live_view_frame(jpeg)
    app.processEvents()
    cropped = preview._live_pixmap
    assert cropped is not None
    assert (cropped.width(), cropped.height()) == expected_size
    assert cropped.width() * expected_aspect[1] == cropped.height() * expected_aspect[0]
    assert abs(preview.preview.width() / preview.preview.height() -
               expected_aspect[0] / expected_aspect[1]) < 0.01
    if slot_size == (520, 720):
        assert cropped.toImage().pixelColor(2, 100).green() > 100
        assert cropped.toImage().pixelColor(cropped.width() - 3, 100).green() > 100
    else:
        assert cropped.toImage().pixelColor(2, 100).red() > 200
        assert cropped.toImage().pixelColor(cropped.width() - 3, 100).blue() > 200

    preview.live_view_mirror = True
    preview.set_live_view_frame(jpeg)
    mirrored = preview._live_pixmap
    assert mirrored is not None
    assert mirrored.size() == cropped.size()
    if slot_size == (500, 350):
        assert mirrored.toImage().pixelColor(2, 100).blue() > 200
        assert mirrored.toImage().pixelColor(mirrored.width() - 3, 100).red() > 200
    assert bytes(encoded) == jpeg
