from __future__ import annotations

import os
import sqlite3
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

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
    assert len(dialog.rows) == 6
    for index, row in enumerate(dialog.rows):
        row.input.setText(
            "010-1234-5678" if index < 2 else f"010-1234-56{78 + index:02d}"
        )
    dialog.consent.setChecked(True)

    dialog._register()
    app.processEvents()

    assert dialog.result() == QDialog.DialogCode.Accepted
    assert dialog.phone_numbers.count("01012345678") == 1
    assert len(dialog.phone_numbers) == 5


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
