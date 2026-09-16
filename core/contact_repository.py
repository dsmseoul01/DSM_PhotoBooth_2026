from __future__ import annotations

import re
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path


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


def normalize_phone(value: str) -> str:
    digits = re.sub(r"\D", "", value)
    if not 9 <= len(digits) <= 11:
        raise ValueError("전화번호를 정확히 입력해 주세요.")
    return digits
