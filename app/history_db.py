from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

from .models import now_tehran
from .store import DB_PATH

MAX_EVENTS = 50000
_PRUNE_EVERY = 200


class HistoryDB:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = str(path or DB_PATH)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._since_prune = 0
        self._conn = sqlite3.connect(self.path, timeout=10.0, check_same_thread=False)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA busy_timeout=5000")
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts TEXT NOT NULL,
                plc_id TEXT,
                plc_name TEXT,
                level TEXT NOT NULL,
                category TEXT NOT NULL,
                message TEXT NOT NULL
            )
            """
        )
        self._conn.execute("CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts)")
        self._prune_locked()
        self._conn.commit()

    def _prune_locked(self) -> None:
        row = self._conn.execute(
            "SELECT id FROM events ORDER BY id DESC LIMIT 1 OFFSET ?",
            (MAX_EVENTS,),
        ).fetchone()
        if row is not None:
            self._conn.execute("DELETE FROM events WHERE id <= ?", (row[0],))

    def add(
        self,
        plc_id: str,
        plc_name: str,
        level: str,
        category: str,
        message: str,
    ) -> None:
        ts = now_tehran().isoformat(timespec="seconds")
        with self._lock:
            self._conn.execute(
                "INSERT INTO events (ts, plc_id, plc_name, level, category, message)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (ts, plc_id, plc_name, level, category, message),
            )
            self._since_prune += 1
            if self._since_prune >= _PRUNE_EVERY:
                self._since_prune = 0
                self._prune_locked()
            self._conn.commit()

    def _where(self, plc_id: str | None, ts_from: str | None, ts_to: str | None):
        clauses, params = [], []
        if plc_id:
            clauses.append("plc_id = ?")
            params.append(plc_id)
        if ts_from:
            clauses.append("ts >= ?")
            params.append(ts_from)
        if ts_to:
            clauses.append("ts <= ?")
            params.append(ts_to)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        return where, params

    def query(
        self,
        plc_id: str | None = None,
        ts_from: str | None = None,
        ts_to: str | None = None,
        limit: int = 5000,
    ) -> list[tuple]:
        where, params = self._where(plc_id, ts_from, ts_to)
        sql = (
            "SELECT ts, plc_name, level, category, message FROM events"
            + where
            + " ORDER BY id DESC LIMIT ?"
        )
        with self._lock:
            cur = self._conn.execute(sql, params + [limit])
            return cur.fetchall()

    def summary(
        self,
        plc_id: str | None = None,
        ts_from: str | None = None,
        ts_to: str | None = None,
    ) -> list[tuple]:
        where, params = self._where(plc_id, ts_from, ts_to)
        sql = (
            "SELECT plc_name,"
            " SUM(CASE WHEN level='error' THEN 1 ELSE 0 END),"
            " SUM(CASE WHEN level='warning' THEN 1 ELSE 0 END),"
            " COUNT(*), MAX(ts)"
            " FROM events"
            + where
            + " GROUP BY plc_name ORDER BY plc_name"
        )
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def clear(self, plc_id: str | None = None) -> None:
        with self._lock:
            if plc_id:
                self._conn.execute("DELETE FROM events WHERE plc_id = ?", (plc_id,))
            else:
                self._conn.execute("DELETE FROM events")
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
