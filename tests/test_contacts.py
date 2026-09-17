from __future__ import annotations

import os
import csv
import sqlite3
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from core.contact_repository import SQLiteContactRepository  # noqa: E402
from ui.contact_dialog import ContactDialog  # noqa: E402


def test_contact_dialog_blocks_registration_without_consent() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = ContactDialog()
    dialog.rows[0].input.setText("010-1234-5678")

    dialog._register()
    app.processEvents()

    assert dialog.result() != QDialog.DialogCode.Accepted
    assert not dialog.error_label.isHidden()
    assert dialog.phone_numbers == []


def test_contact_dialog_deduplicates_and_limits_rows() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = ContactDialog()
    for _ in range(8):
        dialog.add_contact_row()
    assert len(dialog.rows) == 4
    for index, row in enumerate(dialog.rows):
        row.input.setText(
            "010-1234-5678" if index < 2 else f"010-1234-56{78 + index:02d}"
        )
    dialog.consent.setChecked(True)

    dialog._register()
    app.processEvents()

    assert dialog.result() == QDialog.DialogCode.Accepted
    assert dialog.phone_numbers.count("01012345678") == 1
    assert len(dialog.phone_numbers) == 3


def test_touch_keypad_formats_backspaces_clears_and_limits_to_eleven_digits() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = ContactDialog()

    for digit in "01012345678":
        dialog.keypad_buttons[digit].click()
    assert dialog.rows[0].input.text() == "010-1234-5678"
    assert dialog.rows[0].input.digits() == "01012345678"

    dialog.keypad_buttons["←"].click()
    assert dialog.rows[0].input.text() == "010-1234-567"
    dialog.keypad_buttons["8"].click()
    dialog.keypad_buttons["9"].click()
    assert dialog.rows[0].input.text() == "010-1234-5678"

    dialog.keypad_buttons["지우기"].click()
    assert dialog.rows[0].input.text() == ""
    app.processEvents()


def test_keypad_edits_only_active_contact_and_new_row_becomes_active() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = ContactDialog()
    first_row = dialog.rows[0]
    dialog.add_contact_row()
    second_row = dialog.rows[1]

    for digit in "01098765432":
        dialog.keypad_buttons[digit].click()
    assert first_row.input.text() == ""
    assert second_row.input.text() == "010-9876-5432"
    assert second_row.input.property("contactActive") is True

    dialog._set_active_row(first_row)
    for digit in "01012345678":
        dialog.keypad_buttons[digit].click()
    assert first_row.input.text() == "010-1234-5678"
    assert second_row.input.text() == "010-9876-5432"
    assert first_row.input.property("contactActive") is True
    assert second_row.input.property("contactActive") is False
    app.processEvents()


def test_keypad_size_stays_fixed_when_contact_rows_are_added() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = ContactDialog()
    dialog.show()
    app.processEvents()
    initial_host_size = dialog.keypad_host.size()
    initial_button_sizes = {
        label: button.size() for label, button in dialog.keypad_buttons.items()
    }
    assert dialog.add_button.isVisible()

    while len(dialog.rows) < dialog.MAX_CONTACTS:
        dialog.add_contact_row()
    app.processEvents()

    assert not dialog.add_button.isVisible()
    assert dialog.keypad_host.size() == initial_host_size
    assert {
        label: button.size() for label, button in dialog.keypad_buttons.items()
    } == initial_button_sizes
    assert all(
        (button.width(), button.height()) == dialog.KEYPAD_BUTTON_SIZE
        for button in dialog.keypad_buttons.values()
    )
    dialog.remove_contact_row(dialog.rows[-1])
    app.processEvents()
    assert len(dialog.rows) == 3
    assert dialog.add_button.isVisible()
    dialog.close()


def test_physical_keyboard_uses_same_format_and_invalid_length_is_blocked() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = ContactDialog()
    dialog.show()
    dialog.rows[0].input.setFocus()

    QTest.keyClicks(dialog.rows[0].input, "0101234567899")
    app.processEvents()
    assert dialog.rows[0].input.text() == "010-1234-5678"
    assert dialog.rows[0].input.digits() == "01012345678"

    dialog.rows[0].input.set_digits("0101234567")
    dialog.consent.setChecked(True)
    dialog._register()
    app.processEvents()
    assert dialog.result() != QDialog.DialogCode.Accepted
    assert "11자리" in dialog.error_label.text()
    dialog.close()


def test_sqlite_repository_stores_one_session_with_multiple_contacts(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "data" / "contact_requests.sqlite3"
    result_path = tmp_path / "sessions" / "session-1" / "result.jpg"
    result_path.parent.mkdir(parents=True)
    result_path.write_bytes(b"result")
    repository = SQLiteContactRepository(database_path)

    saved = repository.save_request(
        "session-1",
        result_path,
        ["010-1234-5678", "01012345678", "010-9876-5432"],
    )
    saved_again = repository.save_request(
        "session-1", result_path, ["010-9876-5432"]
    )

    assert saved == 2
    assert saved_again == 0
    with sqlite3.connect(database_path) as connection:
        assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1
        rows = connection.execute(
            "SELECT session_id, phone_number FROM contacts ORDER BY phone_number"
        ).fetchall()
    assert rows == [
        ("session-1", "01012345678"),
        ("session-1", "01098765432"),
    ]

    stats = repository.get_stats()
    assert stats.contact_count == 2
    assert stats.session_count == 1


def test_csv_export_has_bom_and_one_row_per_contact(tmp_path: Path) -> None:
    repository = SQLiteContactRepository(tmp_path / "contact_requests.sqlite3")
    result_path = tmp_path / "sessions" / "session-1" / "result.jpg"
    result_path.parent.mkdir(parents=True)
    result_path.write_bytes(b"result")
    repository.save_request(
        "session-1",
        result_path,
        ["010-1111-2222", "010-3333-4444"],
    )
    output_path = tmp_path / "contacts.csv"

    exported = repository.export_csv(output_path)

    raw = output_path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(raw.decode("utf-8-sig").splitlines()))
    assert rows[0] == [
        "session_id",
        "requested_at",
        "phone_number",
        "created_at",
        "result_path",
    ]
    assert exported == 2
    assert len(rows) == 3
    assert [row[2] for row in rows[1:]] == ["01011112222", "01033334444"]


def test_empty_database_exports_header_only(tmp_path: Path) -> None:
    repository = SQLiteContactRepository(tmp_path / "contact_requests.sqlite3")
    output_path = tmp_path / "empty.csv"

    exported = repository.export_csv(output_path)

    assert exported == 0
    rows = list(
        csv.reader(output_path.read_text(encoding="utf-8-sig").splitlines())
    )
    assert rows == [
        [
            "session_id",
            "requested_at",
            "phone_number",
            "created_at",
            "result_path",
        ]
    ]
