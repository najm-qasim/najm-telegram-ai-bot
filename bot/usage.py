"""Per-user daily limits and total-use tracking (SQLite, stdlib only)."""
from __future__ import annotations

import sqlite3
import threading
from datetime import date
from pathlib import Path


class UsageStore:
    def __init__(self, path: str = ":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS usage (
                    user_id INTEGER NOT NULL,
                    day TEXT NOT NULL,
                    count INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (user_id, day)
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS totals (
                    user_id INTEGER PRIMARY KEY,
                    total INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self._conn.commit()

    def today_count(self, user_id: int, today: date | None = None) -> int:
        day = (today or date.today()).isoformat()
        with self._lock:
            row = self._conn.execute(
                "SELECT count FROM usage WHERE user_id=? AND day=?", (user_id, day)
            ).fetchone()
        return int(row[0]) if row else 0

    def total_uses(self, user_id: int) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT total FROM totals WHERE user_id=?", (user_id,)
            ).fetchone()
        return int(row[0]) if row else 0

    def record_use(self, user_id: int, today: date | None = None) -> tuple[int, int]:
        """Record one AI use; return (today_count, total_uses)."""
        day = (today or date.today()).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO usage (user_id, day, count) VALUES (?, ?, 1)
                ON CONFLICT(user_id, day) DO UPDATE SET count = count + 1
                """,
                (user_id, day),
            )
            self._conn.execute(
                """
                INSERT INTO totals (user_id, total) VALUES (?, 1)
                ON CONFLICT(user_id) DO UPDATE SET total = total + 1
                """,
                (user_id,),
            )
            self._conn.commit()
        return self.today_count(user_id, today), self.total_uses(user_id)

    def close(self) -> None:
        with self._lock:
            self._conn.close()
