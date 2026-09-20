from __future__ import annotations

from io import BytesIO

from PIL import Image

from workers.frame_preview_worker import FramePreviewWorker


def test_frame_preview_worker_renders_full_size_once_for_display_scaling() -> None:
    class Composer:
        canvas_size = (1200, 1800)

        def __init__(self) -> None:
            self.requested_sizes: list[tuple[int, int]] = []

        def render_preview(self, _paths, _layout_id, _frame_id, preview_size):
            self.requested_sizes.append(preview_size)
            return Image.new("RGB", preview_size, "red")

    composer = Composer()
    worker = FramePreviewWorker(
        composer, [], "grid_2x2", [{"id": "one"}, {"id": "two"}]
    )
    results = []
    worker.completed.connect(results.append)
    worker.run()

    assert composer.requested_sizes == [(1200, 1800), (1200, 1800)]
    assert len(results) == 1
    for full_data in results[0].values():
        with Image.open(BytesIO(full_data)) as full_preview:
            assert full_preview.size == (1200, 1800)
