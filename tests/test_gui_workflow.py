from __future__ import annotations

import os
import time
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from typing import Callable

import pytest
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QSize, Qt  # noqa: E402
from PySide6.QtGui import QColor, QPixmap  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QFrame,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
)

from core.config import load_config  # noqa: E402
from core.operator_settings import OperatorSettings, OperatorSettingsStore  # noqa: E402
from ui.dialogs import (  # noqa: E402
    USER_DIALOG_MINIMUM_WIDTH,
    ask_user_confirmation,
    configure_user_message_box,
)
from ui.main_window import MainWindow  # noqa: E402
from ui.frame_design_page import FrameDesignPage  # noqa: E402
from ui.photo_selection_page import PhotoSelectionPage  # noqa: E402
from ui.result_page import ResultPage  # noqa: E402
from ui.styles import APP_STYLE  # noqa: E402
from ui.shooting_page import ShootingPage  # noqa: E402
from ui.waiting_page import WaitingPage  # noqa: E402


def wait_until(
    app: QApplication, predicate: Callable[[], bool], timeout: float = 5
) -> None:
    started_at = time.monotonic()
    while not predicate():
        app.processEvents()
        if time.monotonic() - started_at > timeout:
            raise AssertionError("GUI 작업이 제한 시간 안에 완료되지 않았습니다.")
        time.sleep(0.005)
    app.processEvents()


def close_test_window(window: MainWindow) -> None:
    window._confirm_close = lambda: True
    assert window.close()


def fast_config(tmp_path: Path):
    root = Path(__file__).resolve().parents[1]
    base_config = load_config(
        root / "config" / "config.json", root, load_operator_settings=False
    )
    return replace(
        base_config,
        camera_mode="mock",
        printer_mode="mock",
        first_countdown_seconds=1,
        countdown_seconds=1,
        countdown_interval_ms=1,
        mock_capture_delay_ms=0,
        mock_print_delay_ms=5,
        session_directory=tmp_path / "sessions",
        mock_source_directory=tmp_path / "empty_sources",
        operator_settings_path=tmp_path / "operator_settings.json",
    )


def prepare_print_result(tmp_path: Path, maximum: int = 4) -> MainWindow:
    config = replace(fast_config(tmp_path), max_print_copies=maximum)
    window = MainWindow(config)
    result_path = tmp_path / "print-session" / "result.jpg"
    result_path.parent.mkdir(parents=True)
    Image.new("RGB", (1200, 1800), "white").save(result_path)
    window._current_result_path = result_path
    window.result_page.set_max_print_copies(maximum)
    window.result_page.set_result(result_path, "2×2 4컷 · 테스트")
    return window


def select_photos_and_finish(
    app: QApplication,
    window: MainWindow,
    order: tuple[int, int, int, int] = (0, 1, 2, 3),
) -> str:
    wait_until(app, lambda: window.stack.currentWidget() is window.photo_selection_page)
    page = window.photo_selection_page
    photo_texts = [label.text() for label in page.findChildren(QLabel)]
    assert "선택한 순서대로 1 → 2 → 3 → 4 위치에 배치됩니다" not in photo_texts
    assert "사진 배치 미리보기" not in photo_texts
    for index in order:
        page.select_index(index)
    assert page.model is not None
    assert page.model.selected_indices == order
    wait_until(
        app,
        lambda: window._selection_preview_thread is None
        and window._queued_selection_preview_request is None,
    )
    assert not page._preview_pixmap.isNull()
    assert page.confirm_button.isEnabled()
    page.confirm_button.click()
    wait_until(app, lambda: window.stack.currentWidget() is window.frame_design_page)
    frame_texts = [
        label.text() for label in window.frame_design_page.findChildren(QLabel)
    ]
    assert not any("방금 고른 사진으로 비교해 보세요" in text for text in frame_texts)
    assert len(window.frame_design_page.cards) == len(
        window.config.frames_for(window._selected_layout_id)
    )
    assert window._selected_photo_paths == [page.model.photos[index] for index in order]
    assert all(
        not card.source_preview.isNull()
        for card in window.frame_design_page.cards.values()
    )
    assert window._current_session is not None
    assert not window._current_session.result_path.exists()
    chosen_frame_id = str(window.config.frames_for(window._selected_layout_id)[-1]["id"])
    window.frame_design_page.select_frame(chosen_frame_id)
    wait_until(app, window.frame_design_page.capture_button.isEnabled)
    window.frame_design_page.capture_button.click()
    wait_until(app, lambda: window.stack.currentWidget() is window.result_page)
    return chosen_frame_id


@pytest.mark.parametrize("layout_id", ["grid_2x2", "vertical_strip"])
def test_full_gui_capture_and_mock_print_flow(
    tmp_path: Path, layout_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))

    assert window.stack.currentWidget() is window.waiting_page
    assert window.waiting_page.request_start()
    app.processEvents()
    assert window.stack.currentWidget() is window.frame_selection_page
    assert window.frame_selection_page.selected_layout_id is None
    assert not window.frame_selection_page.capture_button.isEnabled()
    assert window.frame_selection_page.cards["grid_2x2"].thumbnail.pixmap.size() == (
        QSize(1200, 1800)
    )
    assert window.frame_selection_page.cards[
        "vertical_strip"
    ].thumbnail.pixmap.size() == QSize(600, 1800)
    assert (
        window.frame_selection_page.cards["vertical_strip"].description_label.text()
        == "한 장(4x6 인화지)에 2쌍으로 인쇄 • 반으로 잘라 사용"
    )
    assert not window.frame_selection_page.cards["grid_2x2"].description_label.text()

    window.frame_selection_page.select_layout(layout_id)
    assert window.frame_selection_page.cards[layout_id].property("cardSelected")
    assert window.frame_selection_page.capture_button.isEnabled()
    window.frame_selection_page.capture_button.click()
    assert window.shooting_page.preview._crop_aspect == (
        (13, 18) if layout_id == "grid_2x2" else (10, 7)
    )
    assert window._camera.is_live_view_active()
    chosen_frame_id = select_photos_and_finish(app, window)

    results = list((tmp_path / "sessions").glob("*/result.jpg"))
    assert len(results) == 1
    assert window._thread is None
    assert not window._camera.is_live_view_active()
    assert window._camera.live_view_start_count == 1
    assert window._camera.live_view_stop_count == 1
    assert not window.result_page._pixmap.isNull()
    assert window.result_page._pixmap.width() == 1200
    assert window.result_page._pixmap.height() == 1800
    assert window.result_page._result_path == results[0]
    assert (
        window.result_page.status_label.text()
        == "사진이 안전하게 저장되었습니다"
    )
    assert (not window.result_page.cut_guide_label.isHidden()) == (
        layout_id == "vertical_strip"
    )
    assert (
        window.result_page.cut_guide_label.text()
        == "가운데를 잘라 사용해 주세요."
    )
    assert layout_id == window._selected_layout_id
    assert window._selected_frame_id == chosen_frame_id

    window.result_page.increase_copies()
    window.result_page.increase_copies()
    assert window.result_page.selected_print_copies == 3
    monkeypatch.setattr(window, "_confirm_print", lambda copies: True)
    window.result_page.print_button.click()
    window.start_print()  # A duplicate request while busy must be ignored.
    wait_until(app, lambda: window._print_thread is None)
    assert window._printer.print_count == 3
    assert window._printer.last_copy_count == 3
    assert window.result_page.print_status.text() == "3장 인쇄가 완료되었습니다"
    assert window.result_page.print_button.text() == "재인쇄"
    assert window.result_page.print_button.objectName() == "secondary"
    assert window.result_page.retake_button.objectName() == ""
    assert window.result_page.total_printed_copies == 3
    assert not window.result_page.print_button.isEnabled()
    window.start_print()
    app.processEvents()
    assert window._print_thread is None
    assert window._printer.print_count == 3
    close_test_window(window)


def test_shooting_page_labels_capture_progress() -> None:
    app = QApplication.instance() or QApplication([])
    page = ShootingPage()

    page.update_countdown(5, 2, 4)
    app.processEvents()

    assert page.progress_caption.text() == "촬영 횟수"
    assert page.progress.text() == "2 / 4"
    assert page.countdown.text() == "5"


@pytest.mark.parametrize("width,height", [(1920, 1080), (1280, 720), (1000, 700)])
def test_shooting_live_view_stays_centered_at_different_window_sizes(
    width: int, height: int
) -> None:
    app = QApplication.instance() or QApplication([])
    page = ShootingPage()
    page.resize(width, height)
    page.show()
    app.processEvents()

    preview_center = page.preview.preview.mapTo(
        page, page.preview.preview.rect().center()
    ).x()
    message_center = page.message.mapTo(page, page.message.rect().center()).x()
    assert abs(preview_center - page.rect().center().x()) <= 1
    assert abs(message_center - page.rect().center().x()) <= 1
    assert page.progress.text() == "1 / 4"
    assert page.countdown.text() == "8"
    page.close()


def test_waiting_page_uses_full_screen_start_without_primary_button() -> None:
    app = QApplication.instance() or QApplication([])
    page = WaitingPage()
    starts: list[bool] = []
    page.start_requested.connect(lambda: starts.append(True))
    page.resize(1000, 700)
    page.show()

    QTest.mouseClick(page, Qt.MouseButton.LeftButton)
    assert starts == []
    page.set_camera_status(True, mock=True)
    QTest.mouseClick(page, Qt.MouseButton.LeftButton)
    assert starts == [True]
    assert page.title.alignment() == Qt.AlignmentFlag.AlignCenter
    assert page.title.text() == "DSM Seoul1 Photo Booth"
    assert page.title.property("alluraFont") is True
    assert page.subtitle.alignment() == Qt.AlignmentFlag.AlignCenter
    assert page.start_prompt.alignment() == Qt.AlignmentFlag.AlignCenter
    assert page.start_prompt.text() == "화면을 터치해 시작하세요"
    assert page._prompt_pulse.duration() == 1800
    assert page._prompt_pulse.loopCount() == -1
    assert [button for button in page.findChildren(QPushButton) if not button.isHidden()] == [page.admin_button]
    assert page.camera_refresh_button.isHidden()  # real mode only
    page.hide()
    app.processEvents()


def test_user_message_box_uses_shared_touch_friendly_style() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = QMessageBox()
    dialog.setText("인쇄할까요?")
    dialog.setInformativeText("선택한 수량 2장을 인쇄합니다.")
    dialog.addButton("취소", QMessageBox.ButtonRole.RejectRole)
    dialog.addButton("인쇄", QMessageBox.ButtonRole.AcceptRole)

    configure_user_message_box(dialog)

    assert dialog.objectName() == "userMessageBox"
    assert dialog.minimumWidth() == USER_DIALOG_MINIMUM_WIDTH
    assert dialog.findChild(QLabel, "userDialogTitle") is not None
    assert dialog.findChild(QLabel, "userDialogBody") is not None
    assert all(button.minimumHeight() >= 58 for button in dialog.buttons())
    assert all(button.minimumWidth() >= 136 for button in dialog.buttons())
    assert dialog.layout() is not None
    assert dialog.layout().contentsMargins().left() == 30
    app.processEvents()


def test_result_action_hierarchy(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))
    assert window.open_admin_with_pin(window.config.admin_pin)
    assert not list(tmp_path.rglob("*.sqlite3"))
    assert not any(
        label.text() == "연락처 수집"
        for label in window.admin_page.findChildren(QLabel)
    )
    assert window.result_page.receive_button.text() == "사진 QR로 받기"
    assert window.result_page.receive_button.objectName() == "compactSecondary"
    assert window.result_page.retake_button.text() == "처음으로"
    assert window.result_page.retake_button.objectName() == "secondary"
    assert window.result_page.print_button.text() == "인쇄하기"
    assert window.result_page.print_button.objectName() == ""
    close_test_window(window)


def test_result_page_preview_keeps_aspect_ratio_and_layout_guide(
    tmp_path: Path,
) -> None:
    app = QApplication.instance() or QApplication([])
    result_path = tmp_path / "result.jpg"
    Image.new("RGB", (1200, 1800), "white").save(result_path)
    page = ResultPage()
    page.resize(1920, 1080)
    page.show()
    page.set_result(result_path, "테스트", "grid_2x2")
    app.processEvents()

    shown = page.preview.pixmap()
    assert shown is not None and not shown.isNull()
    assert shown.width() * 3 == shown.height() * 2
    assert shown.width() <= 500
    assert shown.height() <= 750
    assert page.cut_guide_label.isHidden()
    button_gap = (
        page.print_button.geometry().left()
        - page.retake_button.geometry().right()
        - 1
    )
    assert button_gap >= 16

    page.set_result(result_path, "테스트", "vertical_strip")
    app.processEvents()
    assert not page.cut_guide_label.isHidden()
    page.close()


def test_result_qr_keeps_print_controls_clear_of_bottom_buttons() -> None:
    app = QApplication.instance() or QApplication([])
    old_style = app.styleSheet()
    app.setStyleSheet(APP_STYLE)
    page = ResultPage()
    qr = BytesIO()
    Image.new("RGB", (180, 180), "white").save(qr, "PNG")
    try:
        page.resize(1920, 1080)
        page.show()
        page.set_qr_ready(qr.getvalue())
        page.request_qr()
        app.processEvents()
        qr_guide = page.findChild(QLabel, "qrGuide")
        assert qr_guide is not None
        assert qr_guide.text() == "사진은 24시간 동안 다운로드할 수 있습니다."
        assert qr_guide.mapTo(page.qr_panel, qr_guide.rect().topLeft()).y() > (
            page.qr_image.mapTo(page.qr_panel, page.qr_image.rect().bottomLeft()).y()
        )
        print_panel = page.findChild(QFrame, "resultPrintPanel")
        action_panel = page.findChild(QFrame, "resultActionPanel")
        assert print_panel is not None and action_panel is not None
        print_bottom = print_panel.mapTo(
            action_panel, print_panel.rect().bottomLeft()
        ).y()
        buttons_top = page.retake_button.mapTo(
            action_panel, page.retake_button.rect().topLeft()
        ).y()
        assert 10 <= buttons_top - print_bottom <= 12
    finally:
        page.close()
        app.setStyleSheet(old_style)


def test_photo_cards_keep_geometry_and_show_order_badges(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    paths: list[Path] = []
    for index in range(4):
        path = tmp_path / f"photo_{index}.jpg"
        Image.new("RGB", (900, 600), (50 * index, 80, 120)).save(path)
        paths.append(path)
    page = PhotoSelectionPage()
    page.resize(1100, 800)
    page.set_photos(paths)
    page.show()
    app.processEvents()
    before = [(card.size(), card.pos()) for card in page.cards]

    for index in (2, 0, 3, 1):
        page.select_index(index)
        app.processEvents()

    after = [(card.size(), card.pos()) for card in page.cards]
    assert before == after
    assert [page.cards[index].badge.text() for index in (2, 0, 3, 1)] == [
        "1",
        "2",
        "3",
        "4",
    ]
    assert all(page.cards[index].selection_overlay.isVisible() for index in range(4))

    page.select_index(0)
    app.processEvents()
    assert page.cards[2].badge.text() == "1"
    assert page.cards[3].badge.text() == "2"
    assert page.cards[1].badge.text() == "3"
    assert before == [(card.size(), card.pos()) for card in page.cards]
    page.close()


@pytest.mark.parametrize("photo_count, expected_columns", [(4, 2), (6, 3), (8, 4)])
def test_photo_cards_fit_without_scrolling_at_kiosk_size(
    tmp_path: Path, photo_count: int, expected_columns: int
) -> None:
    app = QApplication.instance() or QApplication([])
    old_style = app.styleSheet()
    app.setStyleSheet(APP_STYLE)
    paths = []
    for index in range(photo_count):
        path = tmp_path / f"photo_{index}.jpg"
        Image.new("RGB", (900, 600), (50 * index, 80, 120)).save(path)
        paths.append(path)
    page = PhotoSelectionPage()
    try:
        page.resize(1920, 1080)
        page.set_photos(paths)
        page.show()
        app.processEvents()
        assert page.grid_scroll.verticalScrollBar().maximum() == 0
        assert page._column_count == expected_columns
        assert page.cards[0].y() == page.cards[1].y()
        assert page.cards[expected_columns].y() > page.cards[0].y()
        assert page.cards[0].height() > 210
        assert page.cards[-1].geometry().bottom() < page.grid_host.height()
    finally:
        page.close()
        app.setStyleSheet(old_style)


def test_grid_photo_panel_uses_extra_height_without_changing_vertical_layout(
    tmp_path: Path,
) -> None:
    app = QApplication.instance() or QApplication([])
    paths = []
    for index in range(6):
        path = tmp_path / f"photo_{index}.jpg"
        Image.new("RGB", (900, 600), (30 * index, 80, 120)).save(path)
        paths.append(path)
    pages = [PhotoSelectionPage() for _ in range(3)]
    normal, grid, vertical = pages
    try:
        for page in pages:
            page.resize(1920, 1080)
        normal.set_photos(paths)
        grid.set_preview_layout(
            [[55, 80, 520, 720]], [[0, 0]], (1200, 1800), "grid_2x2"
        )
        grid.set_photos(paths)
        vertical.set_preview_layout(
            [[50, 60, 500, 350]], [[0, 0], [600, 0]],
            (1200, 1800), "vertical_strip",
        )
        vertical.set_photos(paths)
        for page in pages:
            page.show()
        app.processEvents()

        assert grid.action_panel.x() == normal.action_panel.x()
        assert grid.action_panel.y() == normal.action_panel.y()
        assert grid.action_panel.width() == normal.action_panel.width()
        assert grid.action_panel.height() == 810
        assert normal.action_panel.height() == 700
        assert grid.cards[0].height() > normal.cards[0].height()
        assert grid.final_preview.geometry() == normal.final_preview.geometry()
        assert grid.grid_scroll.verticalScrollBar().maximum() == 0
        assert vertical.action_panel.geometry() == normal.action_panel.geometry()
        assert vertical.cards[0].size() == normal.cards[0].size()
        assert grid.cards[0]._source_pixmap.size() == QSize(520, 720)
        shown = grid.cards[0].thumbnail.pixmap()
        assert shown is not None and abs(shown.width() / shown.height() - 13 / 18) < 0.01
        grid.resize(1440, 900)
        app.processEvents()
        assert grid.size() == QSize(1440, 900)
        assert 700 < grid.action_panel.height() <= 810
        assert grid.grid_scroll.verticalScrollBar().maximum() == 0
        assert grid.cards[0]._source_pixmap.size() == QSize(520, 720)
    finally:
        for page in pages:
            page.close()


def test_frame_design_page_uses_cached_thumbnails_and_one_large_preview() -> None:
    app = QApplication.instance() or QApplication([])
    page = FrameDesignPage()
    frames = [
        {"id": f"frame_{index}"}
        for index in range(11)
    ]
    previews: dict[str, QPixmap] = {}
    for index, frame in enumerate(frames):
        preview = QPixmap(300, 450)
        preview.fill(QColor("#ff0000" if index == 0 else "#0000ff"))
        previews[str(frame["id"])] = preview

    page.set_frames("2×2 4컷", frames, previews, "frame_0", previews)
    page.resize(1920, 1080)
    page.show()
    app.processEvents()

    assert len(page.cards) == 11
    assert all(card.width() == 150 for card in page.cards.values())
    assert page._column_count >= 4
    assert page.card_scroll.verticalScrollBar().maximum() == 0
    assert page._preview_cache == previews
    assert page.selected_frame_id == "frame_0"
    assert not page.large_preview.pixmap().isNull()
    assert page.large_preview.pixmap().toImage().pixelColor(100, 100) == QColor("#ff0000")
    QTest.mouseClick(page.cards["frame_5"], Qt.MouseButton.LeftButton)
    app.processEvents()
    assert page.selected_frame_id == "frame_5"
    assert page.cards["frame_5"].property("cardSelected") is True
    assert page.cards["frame_0"].property("cardSelected") is False
    assert page.large_preview.pixmap().toImage().pixelColor(100, 100) == QColor("#0000ff")
    assert page._preview_cache == previews
    wide_columns = page._column_count
    page.resize(1100, 800)
    app.processEvents()
    assert 1 < page._column_count < wide_columns
    assert page.selected_frame_id == "frame_5"
    assert page.cards["frame_5"].property("cardSelected") is True
    assert page.card_scroll.verticalScrollBar().maximum() > 0, (
        page._column_count,
        page.card_host.size(),
        page.card_host.sizeHint(),
        page.card_scroll.viewport().size(),
        page.card_layout.rowCount(),
    )
    page.close()


@pytest.mark.parametrize("frame_count", [10, 11])
def test_frame_grid_stays_centered_after_window_size_transitions(
    frame_count: int,
) -> None:
    app = QApplication.instance() or QApplication([])
    page = FrameDesignPage()
    frames = [{"id": str(index)} for index in range(frame_count)]
    previews = {str(index): QPixmap(300, 450) for index in range(frame_count)}
    page.set_frames("테스트", frames, previews, "0")
    page.show()

    for width in (1600, 1920, 1600, 1920):
        page.resize(width, 1080)
        app.processEvents()
        assert page._column_count == 5
        first_row = [page.cards[str(index)] for index in range(5)]
        grid_left = first_row[0].x()
        grid_right = first_row[-1].geometry().right() + 1
        assert abs(grid_left + grid_right - page.card_scroll.viewport().width()) <= 1
        assert page.card_scroll.verticalScrollBar().maximum() == 0
        if frame_count == 11:
            assert page.cards["10"].x() == grid_left

    page.close()


def test_frame_design_large_preview_uses_separate_high_quality_cache() -> None:
    app = QApplication.instance() or QApplication([])
    page = FrameDesignPage()
    thumbnail = QPixmap(300, 450)
    thumbnail.fill(QColor("#ff0000"))
    large = QPixmap(420, 630)
    large.fill(QColor("#0000ff"))
    page.set_frames(
        "2×2", [{"id": "one"}],
        {"one": thumbnail}, "one", {"one": large}, "grid_2x2",
    )
    page.resize(1920, 1080)
    page.show()
    app.processEvents()
    assert page.cards["one"].source_preview.size() == QSize(300, 450)
    assert page.large_preview.pixmap().toImage().pixelColor(100, 100) == QColor("#0000ff")
    page.close()


def test_frame_design_keeps_current_preview_until_latest_selection_is_ready() -> None:
    app = QApplication.instance() or QApplication([])
    page = FrameDesignPage()
    thumbnail = QPixmap(300, 450)
    thumbnail.fill(QColor("#777777"))
    initial = QPixmap(420, 630)
    initial.fill(QColor("#ff0000"))
    requested: list[tuple[str, str]] = []
    page.large_preview_requested.connect(
        lambda frame_id, filter_id: requested.append((frame_id, filter_id))
    )
    page.set_frames(
        "2×2",
        [{"id": "one"}, {"id": "two"}, {"id": "three"}],
        {"one": thumbnail, "two": thumbnail, "three": thumbnail},
        "one",
        {"one": initial},
        "grid_2x2",
    )
    page.show()
    app.processEvents()

    page.select_frame("two")
    page.select_frame("three")
    assert requested == [("two", "normal"), ("three", "normal")]
    assert page.large_preview.pixmap().toImage().pixelColor(100, 100) == QColor(
        "#ff0000"
    )

    stale = QPixmap(420, 630)
    stale.fill(QColor("#00ff00"))
    page.set_filtered_large_preview("two", "normal", stale)
    assert page.large_preview.pixmap().toImage().pixelColor(100, 100) == QColor(
        "#ff0000"
    )

    latest = QPixmap(420, 630)
    latest.fill(QColor("#0000ff"))
    page.set_filtered_large_preview("three", "normal", latest)
    assert page.large_preview.pixmap().toImage().pixelColor(100, 100) == QColor(
        "#0000ff"
    )
    page.close()


def test_frame_design_filter_controls_request_only_filtered_large_preview() -> None:
    app = QApplication.instance() or QApplication([])
    page = FrameDesignPage()
    preview = QPixmap(300, 450)
    preview.fill(QColor("#336699"))
    requested: list[tuple[str, str]] = []
    page.large_preview_requested.connect(
        lambda frame_id, filter_id: requested.append((frame_id, filter_id))
    )
    page.set_frames(
        "2×2", [{"id": "one"}],
        {"one": preview}, "one", {"one": preview}, layout_id="grid_2x2",
    )
    page.show()
    app.processEvents()
    assert page.findChild(QLabel, "filterLabel").text() == "필터"
    assert page.selected_filter_id == "normal"
    assert all(button.isVisible() for button in page.filter_buttons.values())
    page.select_filter("bright")
    assert page.selected_filter_id == "bright"
    assert requested == [("one", "bright")]
    assert page.filter_buttons["bright"].property("filterSelected") is True
    assert page.filter_buttons["normal"].property("filterSelected") is False
    page.close()


def test_cut_guide_appears_only_for_vertical_strip_on_all_three_pages() -> None:
    app = QApplication.instance() or QApplication([])
    photo_page = PhotoSelectionPage()
    frame_page = FrameDesignPage()
    result_page = ResultPage()
    thumbnail = QPixmap(300, 450)
    thumbnail.fill(QColor("white"))
    slots = [[50, 60, 500, 350]] * 4
    offsets = [[0, 0], [600, 0]]
    photo_page.set_preview_layout(slots, offsets, (1200, 1800), "vertical_strip")
    frame_page.set_frames(
        "세로 4컷", [{"id": "one"}],
        {"one": thumbnail}, "one", layout_id="vertical_strip",
    )
    for page in (photo_page, frame_page, result_page):
        page.resize(1920, 1080)
        page.show()
    result_page.cut_guide_label.show()
    app.processEvents()
    assert all(
        not page.cut_guide_label.isHidden()
        for page in (photo_page, frame_page, result_page)
    )
    guide_y = [
        page.cut_guide_label.mapTo(page, QPoint(0, 0)).y()
        for page in (photo_page, frame_page, result_page)
    ]
    assert max(guide_y) - min(guide_y) <= 2
    photo_page.set_preview_layout(slots, [[0, 0]], (1200, 1800), "grid_2x2")
    frame_page.set_frames(
        "2×2", [{"id": "one"}],
        {"one": thumbnail}, "one", layout_id="grid_2x2",
    )
    result_page.cut_guide_label.hide()
    assert all(
        page.cut_guide_label.isHidden()
        for page in (photo_page, frame_page, result_page)
    )
    for page in (photo_page, frame_page, result_page):
        page.close()


def test_three_step_previews_share_the_same_large_preview_position() -> None:
    app = QApplication.instance() or QApplication([])
    pages = [PhotoSelectionPage(), FrameDesignPage(), ResultPage()]
    previews = [
        pages[0].final_preview,
        pages[1].large_preview,
        pages[2].preview,
    ]
    for page in pages:
        page.resize(1920, 1080)
        page.show()
    app.processEvents()

    rects = [
        (preview.mapTo(page, QPoint(0, 0)).x(), preview.width(), preview.height())
        for page, preview in zip(pages, previews)
    ]
    assert max(x for x, _, _ in rects) - min(x for x, _, _ in rects) <= 2
    assert max(width for _, width, _ in rects) - min(width for _, width, _ in rects) <= 2
    assert max(height for _, _, height in rects) - min(height for _, _, height in rects) <= 2
    assert all(x < 250 and width <= 420 and height <= 630 for x, width, height in rects)
    panels = [
        pages[0].findChild(QFrame, "stepActionPanel"),
        pages[1].findChild(QFrame, "stepActionPanel"),
        pages[2].findChild(QFrame, "resultActionPanel"),
    ]
    assert all(panel is not None for panel in panels)
    assert all(0.60 <= panel.width() / (1920 - 96 - 30) <= 0.66 for panel in panels)
    for page in pages:
        page.close()


def test_photo_selection_uses_first_valid_frame_for_preview(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))
    window._selected_layout_id = "grid_2x2"
    expected_id = str(window.config.frames_for("grid_2x2")[0]["id"])
    calls: list[tuple[str, str, tuple[int, int]]] = []
    original_render_preview = window._composer.render_preview

    def record_preview(
        paths,
        layout_id,
        frame_id,
        preview_size,
        *,
        cache_session_id=None,
    ):
        calls.append((layout_id, frame_id, preview_size))
        return original_render_preview(
            paths,
            layout_id,
            frame_id,
            preview_size,
            cache_session_id=cache_session_id,
        )

    monkeypatch.setattr(window._composer, "render_preview", record_preview)
    window._update_selection_preview([])
    wait_until(app, lambda: window._selection_preview_thread is None)
    assert calls == [("grid_2x2", expected_id, (1200, 1800))]
    assert not window.photo_selection_page._preview_pixmap.isNull()
    close_test_window(window)


def test_photo_selection_preview_applies_only_latest_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))
    calls: list[int] = []

    def delayed_preview(
        paths,
        _layout_id,
        _frame_id,
        preview_size,
        *,
        cache_session_id=None,
    ):
        del cache_session_id
        calls.append(len(paths))
        if len(paths) == 1:
            time.sleep(0.05)
        colors = {1: "red", 2: "green", 3: "blue"}
        return Image.new("RGB", preview_size, colors[len(paths)])

    monkeypatch.setattr(window._composer, "render_preview", delayed_preview)
    window._update_selection_preview([Path("one.jpg")])
    window._update_selection_preview([Path("one.jpg"), Path("two.jpg")])
    window._update_selection_preview(
        [Path("one.jpg"), Path("two.jpg"), Path("three.jpg")]
    )
    wait_until(
        app,
        lambda: window._selection_preview_thread is None
        and window._queued_selection_preview_request is None,
    )

    assert calls == [1, 3]
    preview = window.photo_selection_page._preview_pixmap.toImage()
    assert preview.pixelColor(20, 20) == QColor("blue")
    close_test_window(window)


def test_print_copy_controls_respect_minimum_and_admin_maximum() -> None:
    app = QApplication.instance() or QApplication([])
    page = ResultPage()
    page.set_max_print_copies(8)

    page.decrease_copies()
    assert page.selected_print_copies == 1
    for _ in range(5):
        page.increase_copies()
    assert page.selected_print_copies == 6
    page.increase_copies()
    page.increase_copies()
    assert page.selected_print_copies == 8
    assert not page.plus_button.isEnabled()
    page.decrease_copies()
    assert page.selected_print_copies == 7
    app.processEvents()


def test_print_and_reprint_require_confirmation_and_respect_session_maximum(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    window = prepare_print_result(tmp_path, maximum=4)
    assert window.result_page.print_status.isHidden()
    print_confirmations: list[int] = []
    confirmations: list[int] = []

    def confirm_print(copies: int) -> bool:
        print_confirmations.append(copies)
        return len(print_confirmations) > 1

    def confirm_reprint(copies: int) -> bool:
        confirmations.append(copies)
        return len(confirmations) > 1

    monkeypatch.setattr(window, "_confirm_print", confirm_print)
    monkeypatch.setattr(window, "_confirm_reprint", confirm_reprint)
    window.result_page.increase_copies()
    assert window.result_page.selected_print_copies == 2
    assert window.result_page.print_confirmation_text(2) == (
        "선택한 수량 2장을 인쇄합니다."
    )

    window.result_page.print_button.click()  # The first print is cancelled.
    app.processEvents()
    assert print_confirmations == [2]
    assert window._print_thread is None
    assert window.result_page.total_printed_copies == 0
    assert window._printer.print_count == 0

    window.result_page.print_button.click()  # The first print is accepted.
    wait_until(app, lambda: window._print_thread is None)
    assert print_confirmations == [2, 2]
    assert confirmations == []
    assert window.result_page.total_printed_copies == 2
    assert window.result_page.remaining_print_copies == 2
    assert window.result_page.print_status.text() == "2장 인쇄가 완료되었습니다"
    assert not window.result_page.print_status.isHidden()
    assert not window.result_page.plus_button.isEnabled()
    assert window.result_page.print_button.text() == "재인쇄"
    assert window.result_page.print_button.objectName() == "secondary"
    assert window.result_page.retake_button.objectName() == ""
    assert window.result_page.reprint_confirmation_text(2) == (
        "동일한 사진을 2장 더 인쇄합니다.\n"
        "이번 세션 누적 4 / 4장"
    )

    window.result_page.print_button.click()  # First confirmation is cancelled.
    app.processEvents()
    assert confirmations == [2]
    assert window._print_thread is None
    assert window.result_page.total_printed_copies == 2
    assert window._printer.print_count == 2

    window.result_page.print_button.click()  # Second confirmation is accepted.
    wait_until(app, lambda: window._print_thread is None)
    assert confirmations == [2, 2]
    assert window.result_page.total_printed_copies == 4
    assert window.result_page.remaining_print_copies == 0
    assert window.result_page.print_status.text() == "2장 재인쇄가 완료되었습니다"
    assert window._printer.print_count == 4
    assert window._printer.print_jobs == 2
    assert not window.result_page.print_button.isEnabled()
    assert not window.result_page.plus_button.isEnabled()
    close_test_window(window)


def test_print_failure_does_not_increase_session_total(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    window = prepare_print_result(tmp_path, maximum=4)
    monkeypatch.setattr(window, "_confirm_print", lambda copies: True)
    window._printer.disconnect()

    window.result_page.print_button.click()
    wait_until(app, lambda: window._print_thread is None)

    assert window.result_page.total_printed_copies == 0
    assert window.result_page.remaining_print_copies == 4
    assert window.result_page.print_button.text() == "인쇄하기"
    assert window.result_page.print_button.objectName() == ""
    assert window.result_page.retake_button.objectName() == "secondary"
    assert window.result_page.print_button.isEnabled()
    assert window._printer.print_count == 0
    close_test_window(window)


def test_failed_reprint_preserves_previous_success_total(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    window = prepare_print_result(tmp_path, maximum=4)
    monkeypatch.setattr(window, "_confirm_print", lambda copies: True)
    monkeypatch.setattr(window, "_confirm_reprint", lambda copies: True)

    window.result_page.print_button.click()
    wait_until(app, lambda: window._print_thread is None)
    assert window.result_page.total_printed_copies == 1
    window._printer.disconnect()

    window.result_page.print_button.click()
    wait_until(app, lambda: window._print_thread is None)

    assert window.result_page.total_printed_copies == 1
    assert window.result_page.remaining_print_copies == 3
    assert window.result_page.print_button.text() == "재인쇄"
    assert window.result_page.print_button.objectName() == "secondary"
    assert window.result_page.retake_button.objectName() == ""
    assert window.result_page.print_button.isEnabled()
    assert window._printer.print_count == 1
    close_test_window(window)


def test_admin_settings_are_applied_and_persisted(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    config = replace(fast_config(tmp_path), countdown_seconds=8)
    window = MainWindow(config)

    assert not window.open_admin_with_pin("wrong")
    assert window.open_admin_with_pin(config.admin_pin)
    assert window.stack.currentWidget() is window.admin_page
    window.admin_page.set_values(10, 6, 7, 8, True, True)
    window.admin_page._save()
    app.processEvents()

    assert window.stack.currentWidget() is window.waiting_page
    assert window.config.first_countdown_seconds == 10
    assert window.config.countdown_seconds == 6
    assert window.config.capture_count == 7
    assert window.config.hide_mouse_cursor
    assert window.config.kiosk_fullscreen
    assert window.isFullScreen()
    assert window.config.max_print_copies == 8
    assert window.result_page.max_print_copies == 8
    saved = OperatorSettingsStore(config.operator_settings_path).load(
        OperatorSettings(8, 4, 1, 10)
    )
    assert saved == OperatorSettings(
        6,
        7,
        8,
        10,
        hide_mouse_cursor=True,
        fullscreen_mode=True,
    )
    close_test_window(window)


def test_f11_toggles_fullscreen_and_persists_setting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    config = replace(
        fast_config(tmp_path),
        first_countdown_seconds=3,
        countdown_seconds=3,
    )
    window = MainWindow(config)
    window.show()
    window.activateWindow()
    window.setFocus()
    app.processEvents()

    assert not window.isFullScreen()
    assert not window.admin_page.fullscreen_checkbox.isChecked()
    QTest.keyClick(window, Qt.Key.Key_F11)
    app.processEvents()

    assert window.isFullScreen()
    assert window.config.kiosk_fullscreen
    assert window.admin_page.fullscreen_checkbox.isChecked()
    loaded = OperatorSettingsStore(config.operator_settings_path).load(
        OperatorSettings(8, 4, 1, 10)
    )
    assert loaded.fullscreen_mode

    monkeypatch.setattr(
        QInputDialog,
        "getText",
        staticmethod(lambda *args, **kwargs: (config.admin_pin, True)),
    )
    QTest.keyClick(window, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    app.processEvents()
    assert window.stack.currentWidget() is window.admin_page
    assert window.isFullScreen()
    assert window.admin_page.fullscreen_checkbox.isChecked()
    QTest.keyClick(window, Qt.Key.Key_Escape)
    app.processEvents()
    assert window.stack.currentWidget() is window.waiting_page
    assert window.isFullScreen()

    QTest.keyClick(window, Qt.Key.Key_F11)
    app.processEvents()
    assert not window.isFullScreen()
    assert not window.config.kiosk_fullscreen
    assert not window.admin_page.fullscreen_checkbox.isChecked()
    loaded = OperatorSettingsStore(config.operator_settings_path).load(
        OperatorSettings(8, 4, 1, 10, fullscreen_mode=True)
    )
    assert not loaded.fullscreen_mode
    close_test_window(window)


def test_admin_checkboxes_share_high_contrast_checkmark_widget(
    tmp_path: Path,
) -> None:
    from ui.check_box import KioskCheckBox

    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))

    assert isinstance(window.admin_page.hide_cursor_checkbox, KioskCheckBox)
    assert isinstance(window.admin_page.fullscreen_checkbox, KioskCheckBox)
    window.admin_page.hide_cursor_checkbox.click()
    window.admin_page.fullscreen_checkbox.click()
    app.processEvents()
    assert window.admin_page.hide_cursor_checkbox.isChecked()
    assert window.admin_page.fullscreen_checkbox.isChecked()
    close_test_window(window)


def test_six_captures_require_ordered_four_photo_selection(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    config = replace(fast_config(tmp_path), capture_count=6)
    window = MainWindow(config)

    window.start_capture("grid_2x2")
    wait_until(
        app, lambda: window.stack.currentWidget() is window.photo_selection_page
    )

    originals = list((tmp_path / "sessions").glob("*/original_*.jpg"))
    assert len(originals) == 6
    page = window.photo_selection_page
    assert len(page.cards) == 6
    for index in (4, 1, 5, 2):
        page.select_index(index)
    assert page.model is not None
    assert page.model.selected_indices == (4, 1, 5, 2)
    assert [page.cards[index].badge.text() for index in (4, 1, 5, 2)] == [
        "1",
        "2",
        "3",
        "4",
    ]
    page.select_index(3)
    assert page.model.selected_indices == (4, 1, 5, 2)
    assert page.confirm_button.isEnabled()

    page.confirm_button.click()
    wait_until(app, lambda: window.stack.currentWidget() is window.frame_design_page)
    window.frame_design_page.select_frame(
        window.config.default_frame_id_for("grid_2x2")
    )
    wait_until(app, window.frame_design_page.capture_button.isEnabled)
    window.frame_design_page.capture_button.click()
    wait_until(app, lambda: window.stack.currentWidget() is window.result_page)
    assert list((tmp_path / "sessions").glob("*/result.jpg"))
    assert len(originals) == 6
    close_test_window(window)


def test_four_captures_always_require_order_selection(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))

    window.start_capture("grid_2x2")
    wait_until(
        app, lambda: window.stack.currentWidget() is window.photo_selection_page
    )
    assert len(window.photo_selection_page.cards) == 4
    select_photos_and_finish(app, window, (2, 0, 3, 1))

    assert list((tmp_path / "sessions").glob("*/result.jpg"))
    assert len(list((tmp_path / "sessions").glob("*/original_*.jpg"))) == 4
    close_test_window(window)


def test_result_home_preserves_session_and_resets_ui(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))

    window.show_frame_selection()
    window.start_capture("grid_2x2")
    select_photos_and_finish(app, window)
    first_result = window._current_result_path
    window.result_page.finish_print(True, 1)
    assert window.result_page.total_printed_copies == 1
    assert window.result_page.print_button.text() == "재인쇄"

    window.result_page.retake_button.click()
    app.processEvents()
    assert window.stack.currentWidget() is window.waiting_page
    assert first_result is not None and first_result.is_file()
    assert window.frame_selection_page.selected_layout_id is None
    assert not window.frame_selection_page.capture_button.isEnabled()
    assert window.photo_selection_page.model is None
    assert window.frame_design_page.selected_frame_id == ""
    assert window.result_page.total_printed_copies == 0
    assert window.result_page.print_button.text() == "인쇄하기"
    assert window.result_page.print_button.objectName() == ""
    assert window.result_page.retake_button.objectName() == "secondary"
    window.show_frame_selection()
    window.start_capture("vertical_strip")
    select_photos_and_finish(app, window)

    results = list((tmp_path / "sessions").glob("*/result.jpg"))
    assert len(results) == 2
    assert window._current_result_path != first_result
    assert window.result_page.total_printed_copies == 0
    assert all(len(list(path.parent.glob("original_*.jpg"))) == 4 for path in results)
    close_test_window(window)


def test_close_during_capture_uses_confirmation_and_stops_thread(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    config = replace(
        fast_config(tmp_path),
        first_countdown_seconds=20,
        countdown_seconds=20,
        countdown_interval_ms=50,
    )
    window = MainWindow(config)
    window.start_capture("grid_2x2")
    thread = window._thread
    assert thread is not None
    decisions = iter((False, True))
    window._confirm_close = lambda: next(decisions)

    assert not window.close()
    app.processEvents()
    assert thread.isRunning()
    assert window.close()
    app.processEvents()
    assert not thread.isRunning()
    assert not window._camera.is_connected()


def test_close_cancel_keeps_window_and_exit_reuses_cleanup(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))
    decisions = iter((False, True))
    window._confirm_close = lambda: next(decisions)

    assert not window.close()
    app.processEvents()
    assert window._camera.is_connected()
    assert window._printer.is_available()

    assert window.close()
    app.processEvents()
    assert not window._camera.is_connected()
    assert not window._printer.is_available()


def test_capture_home_safely_cancels_and_returns_to_waiting(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    config = replace(
        fast_config(tmp_path),
        first_countdown_seconds=20,
        countdown_seconds=20,
        countdown_interval_ms=50,
    )
    window = MainWindow(config)
    assert window.waiting_page.findChild(QLabel, "preview") is None
    assert not window._camera.is_live_view_active()
    assert window._camera.live_view_start_count == 0
    window.start_capture("grid_2x2")
    assert window._camera.is_live_view_active()
    assert window._camera.live_view_start_count == 1

    assert window.cancel_capture_and_return_home()
    wait_until(app, lambda: window._thread is None)

    assert window.stack.currentWidget() is window.waiting_page
    assert not window._return_home_after_capture
    assert not window._camera.is_live_view_active()
    assert window._camera.live_view_stop_count == 1
    close_test_window(window)


def test_preview_slot_touch_deselects_and_renumbers(tmp_path: Path) -> None:
    app = QApplication.instance() or QApplication([])
    paths: list[Path] = []
    for index in range(4):
        path = tmp_path / f"preview_photo_{index}.jpg"
        Image.new("RGB", (900, 600), (40 * index, 90, 130)).save(path)
        paths.append(path)

    page = PhotoSelectionPage()
    slots = [
        [0, 0, 600, 450],
        [0, 450, 600, 450],
        [0, 900, 600, 450],
        [0, 1350, 600, 450],
    ]
    page.set_preview_layout(slots, [[0, 0], [600, 0]], (1200, 1800))
    page.set_photos(paths)
    page.resize(1100, 800)
    page.show()
    app.processEvents()
    preview = QPixmap(360, 540)
    preview.fill(QColor("#777777"))
    page.set_preview(preview)
    for index in (2, 0, 3, 1):
        page.select_index(index)

    assert page.selection_status.text() == "4 / 4"
    assert page.confirm_button.isEnabled()
    shown = page.final_preview.pixmap()
    assert shown is not None and not shown.isNull()
    content = page.final_preview.contentsRect()
    left = content.x() + (content.width() - shown.width()) // 2
    top = content.y() + (content.height() - shown.height()) // 2

    def point_for(canvas_x: int, canvas_y: int) -> QPoint:
        return QPoint(
            left + round(canvas_x * shown.width() / 1200),
            top + round(canvas_y * shown.height() / 1800),
        )

    QTest.mouseClick(
        page.final_preview,
        Qt.MouseButton.LeftButton,
        pos=point_for(900, 675),
    )
    app.processEvents()

    assert page.model is not None
    assert page.model.selected_indices == (2, 3, 1)
    assert page.cards[0].badge.text() == ""
    assert [page.cards[index].badge.text() for index in (2, 3, 1)] == [
        "1",
        "2",
        "3",
    ]
    assert page.selection_status.text() == "3 / 4"
    assert not page.confirm_button.isEnabled()

    QTest.mouseClick(
        page.final_preview,
        Qt.MouseButton.LeftButton,
        pos=point_for(900, 1575),
    )
    app.processEvents()
    assert page.model.selected_indices == (2, 3, 1)
    assert page.selection_status.text() == "3 / 4"
    page.close()


def test_cursor_shortcuts_open_admin_restore_and_persist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    config = replace(
        fast_config(tmp_path),
        first_countdown_seconds=3,
        countdown_seconds=3,
        hide_mouse_cursor=True,
    )
    window = MainWindow(config)
    window.show()
    window.activateWindow()
    window.setFocus()
    app.processEvents()
    monkeypatch.setattr(
        QInputDialog,
        "getText",
        staticmethod(lambda *args, **kwargs: (config.admin_pin, True)),
    )

    assert window._cursor_override_active
    assert window._admin_shortcut.key().toString() == "Ctrl+K"
    QTest.keyClick(
        window,
        Qt.Key.Key_K,
        Qt.KeyboardModifier.ControlModifier,
    )
    app.processEvents()
    assert window.stack.currentWidget() is window.admin_page
    assert not window._cursor_override_active

    QTest.keyClick(window, Qt.Key.Key_Escape)
    app.processEvents()
    assert window.stack.currentWidget() is window.waiting_page
    assert window._cursor_override_active

    QTest.keyClick(
        window,
        Qt.Key.Key_M,
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
    )
    app.processEvents()
    assert not window.config.hide_mouse_cursor
    assert not window._cursor_override_active
    loaded = OperatorSettingsStore(config.operator_settings_path).load(
        OperatorSettings(8, 4, 1, 10, True)
    )
    assert not loaded.hide_mouse_cursor

    QTest.keyClick(
        window,
        Qt.Key.Key_M,
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
    )
    app.processEvents()
    assert window.config.hide_mouse_cursor
    assert window._cursor_override_active
    close_test_window(window)


def test_ctrl_k_during_capture_preserves_running_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    config = replace(
        fast_config(tmp_path),
        first_countdown_seconds=20,
        countdown_seconds=20,
        countdown_interval_ms=50,
    )
    window = MainWindow(config)
    window.show()
    window.activateWindow()
    window.setFocus()
    app.processEvents()
    window.start_capture("grid_2x2")
    capture_thread = window._thread
    monkeypatch.setattr(
        QInputDialog,
        "getText",
        staticmethod(lambda *args, **kwargs: (config.admin_pin, True)),
    )

    QTest.keyClick(window, Qt.Key.Key_K, Qt.KeyboardModifier.ControlModifier)
    app.processEvents()
    assert window.stack.currentWidget() is window.admin_page
    assert window._thread is capture_thread
    assert capture_thread is not None and capture_thread.isRunning()
    assert not window.admin_page.save_button.isEnabled()

    QTest.keyClick(window, Qt.Key.Key_Escape)
    app.processEvents()
    assert window.stack.currentWidget() is window.shooting_page
    assert capture_thread.isRunning()
    assert window.cancel_capture_and_return_home()
    wait_until(app, lambda: window._thread is None)
    close_test_window(window)


def test_alt_f4_uses_close_confirmation_and_dialog_keyboard_defaults(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = QApplication.instance() or QApplication([])
    window = MainWindow(fast_config(tmp_path))
    window.show()
    window.activateWindow()
    window.setFocus()
    app.processEvents()
    close_requests: list[bool] = []
    window._confirm_close = lambda: close_requests.append(True) and False

    QTest.keyClick(window, Qt.Key.Key_F4, Qt.KeyboardModifier.AltModifier)
    app.processEvents()
    assert close_requests == [True]
    assert window.isVisible()

    observed: dict[str, str] = {}

    def inspect_dialog(dialog: QMessageBox) -> int:
        observed["default"] = dialog.defaultButton().text()
        observed["escape"] = dialog.escapeButton().text()
        return 0

    monkeypatch.setattr(QMessageBox, "exec", inspect_dialog)
    assert not ask_user_confirmation(
        window,
        window_title="종료",
        heading="종료할까요?",
        body="",
        accept_text="종료",
        default_accept=True,
    )
    assert observed == {"default": "종료", "escape": "취소"}
    close_test_window(window)
