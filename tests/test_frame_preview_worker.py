from __future__ import annotations

from io import BytesIO

from PIL import Image

from workers.frame_preview_worker import FramePreviewWorker, LargeFramePreviewWorker
from workers.photo_selection_preview_worker import PhotoSelectionPreviewWorker


def test_frame_preview_worker_renders_placeholder_thumbnails_only() -> None:
    class Composer:
        def __init__(self) -> None:
            self.requests: list[tuple[str, str, tuple[int, int]]] = []

        def render_frame_thumbnail(self, layout_id, frame_id, preview_size):
            self.requests.append((layout_id, frame_id, preview_size))
            return Image.new("RGB", preview_size, "red")

    composer = Composer()
    worker = FramePreviewWorker(
        composer, "grid_2x2", [{"id": "one"}, {"id": "two"}]
    )
    results = []
    worker.completed.connect(results.append)
    worker.run()

    assert composer.requests == [
        ("grid_2x2", "one", (300, 450)),
        ("grid_2x2", "two", (300, 450)),
    ]
    assert len(results) == 1
    for thumbnail_data in results[0].values():
        with Image.open(BytesIO(thumbnail_data)) as thumbnail:
            assert thumbnail.size == (300, 450)


def test_large_frame_preview_worker_renders_only_selected_frame_and_filter() -> None:
    class Composer:
        canvas_size = (1200, 1800)

        def __init__(self) -> None:
            self.requests = []

        def render_preview(
            self,
            paths,
            layout_id,
            frame_id,
            preview_size,
            filter_id,
            *,
            cache_session_id=None,
        ):
            self.requests.append(
                (
                    paths,
                    layout_id,
                    frame_id,
                    preview_size,
                    filter_id,
                    cache_session_id,
                )
            )
            return Image.new("RGB", preview_size, "blue")

    composer = Composer()
    worker = LargeFramePreviewWorker(
        composer,
        "session-1",
        [],
        "grid_2x2",
        "05_cream",
        "bright",
    )
    results = []
    worker.completed.connect(lambda *args: results.append(args))
    worker.run()

    assert composer.requests == [
        (
            [],
            "grid_2x2",
            "05_cream",
            (1200, 1800),
            "bright",
            "session-1",
        )
    ]
    assert len(results) == 1
    session_id, frame_id, filter_id, preview_data = results[0]
    assert (session_id, frame_id, filter_id) == (
        "session-1", "05_cream", "bright"
    )
    with Image.open(BytesIO(preview_data)) as preview:
        assert preview.size == (1200, 1800)


def test_photo_selection_preview_worker_uses_session_cache() -> None:
    class Composer:
        canvas_size = (1200, 1800)

        def __init__(self) -> None:
            self.requests = []

        def render_preview(
            self,
            paths,
            layout_id,
            frame_id,
            preview_size,
            *,
            cache_session_id=None,
        ):
            self.requests.append(
                (paths, layout_id, frame_id, preview_size, cache_session_id)
            )
            return Image.new("RGB", preview_size, "green")

    composer = Composer()
    worker = PhotoSelectionPreviewWorker(
        composer,
        "request-1",
        "session-1",
        [],
        "grid_2x2",
        "01_black",
    )
    results = []
    worker.completed.connect(lambda *args: results.append(args))
    worker.run()

    assert composer.requests == [
        ([], "grid_2x2", "01_black", (1200, 1800), "session-1")
    ]
    assert len(results) == 1
    request_id, session_id, preview_data = results[0]
    assert (request_id, session_id) == ("request-1", "session-1")
    with Image.open(BytesIO(preview_data)) as preview:
        assert preview.size == (1200, 1800)
