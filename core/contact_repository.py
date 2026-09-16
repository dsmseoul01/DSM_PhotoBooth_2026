from __future__ import annotations

import csv
import os
import re
import sqlite3
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class ContactStats:
    contact_count: int
    session_count: int


class ContactRepository(ABC):
    @abstractmethod
    def save_request(
        self,
        session_id: str,
        result_path: Path,
        phone_numbers: list[str],
        requested_at: datetime | None = None,
    ) -> int:
        """Persist unique contacts and return the number newly stored."""
        raise NotImplementedError

    @abstractmethod
    def get_stats(self) -> ContactStats:
        raise NotImplementedError

    @abstractmethod
    def export_csv(self, output_path: Path) -> int:
        """Export one row per contact and return the exported row count."""
        raise NotImplementedError


class SQLiteContactRepository(ContactRepository):
    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    requested_at TEXT NOT NULL,
                    result_path TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS contacts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    phone_number TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions(session_id),
                    UNIQUE (session_id, phone_number)
                );
                CREATE INDEX IF NOT EXISTS idx_contacts_session_id
                    ON contacts(session_id);
                """
            )

    def save_request(
        self,
        session_id: str,
        result_path: Path,
        phone_numbers: list[str],
        requested_at: datetime | None = None,
    ) -> int:
        clean_session_id = session_id.strip()
        if not clean_session_id:
            raise ValueError("session_id가 필요합니다.")
        if not result_path.is_file():
            raise ValueError("저장된 결과 사진을 찾을 수 없습니다.")
        normalized = list(dict.fromkeys(normalize_phone(number) for number in phone_numbers))
        if not normalized:
            raise ValueError("전화번호를 하나 이상 입력해 주세요.")
        timestamp = (requested_at or datetime.now()).astimezone().isoformat(
            timespec="seconds"
        )
        inserted = 0
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO sessions(session_id, requested_at, result_path)
                VALUES (?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    result_path = excluded.result_path
                """,
                (clean_session_id, timestamp, str(result_path.resolve())),
            )
            for phone_number in normalized:
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO contacts(
                        session_id, phone_number, created_at
                    ) VALUES (?, ?, ?)
                    """,
                    (clean_session_id, phone_number, timestamp),
                )
                inserted += cursor.rowcount
        return inserted

    def get_stats(self) -> ContactStats:
        with self._connect() as connection:
            contact_count = int(
                connection.execute("SELECT COUNT(*) FROM contacts").fetchone()[0]
            )
            session_count = int(
                connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            )
        return ContactStats(contact_count, session_count)

    def export_csv(self, output_path: Path) -> int:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    sessions.session_id,
                    sessions.requested_at,
                    contacts.phone_number,
                    contacts.created_at,
                    sessions.result_path
                FROM contacts
                INNER JOIN sessions
                    ON sessions.session_id = contacts.session_id
                ORDER BY contacts.id
                """
            ).fetchall()

        temporary_path = output_path.with_name(f"{output_path.name}.tmp")
        try:
            with temporary_path.open(
                "w", encoding="utf-8-sig", newline=""
            ) as output_file:
                writer = csv.writer(output_file)
                writer.writerow(
                    [
                        "session_id",
                        "requested_at",
                        "phone_number",
                        "created_at",
                        "result_path",
                    ]
                )
                writer.writerows(rows)
                output_file.flush()
                os.fsync(output_file.fileno())
            temporary_path.replace(output_path)
        except Exception:
            temporary_path.unlink(missing_ok=True)
            raise
        return len(rows)


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if not 9 <= len(digits) <= 11:
        raise ValueError("전화번호를 정확히 입력해 주세요.")
    return digits
