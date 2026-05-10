"""
database.py — Робота з базою даних SQLite: users, tests, results.
"""

import sqlite3
import logging
from datetime import datetime
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id  TEXT    UNIQUE NOT NULL,
    username TEXT
);

CREATE TABLE IF NOT EXISTS tests (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    test_name  TEXT    NOT NULL UNIQUE,
    time_limit INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS results (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    test_id       INTEGER NOT NULL,
    score_percent REAL    NOT NULL,
    completed_at  DATETIME NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (test_id) REFERENCES tests(id)
);
"""


class Database:
    """Клас для всіх операцій з SQLite."""

    def __init__(self, db_path: str = "bot_data.db"):
        self.db_path = db_path
        self._init_db()

    # ------------------------------------------------------------------ #
    #  Ініціалізація                                                       #
    # ------------------------------------------------------------------ #

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA)
            conn.commit()
        logger.info("Database initialized: %s", self.db_path)

    # ------------------------------------------------------------------ #
    #  Users                                                              #
    # ------------------------------------------------------------------ #

    def get_or_create_user(self, chat_id: str, username: str) -> int:
        """Повертає id існуючого або нового користувача."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM users WHERE chat_id = ?", (chat_id,)
            ).fetchone()
            if row:
                conn.execute(
                    "UPDATE users SET username = ? WHERE chat_id = ?",
                    (username, chat_id),
                )
                conn.commit()
                return row["id"]
            cur = conn.execute(
                "INSERT INTO users (chat_id, username) VALUES (?, ?)",
                (chat_id, username),
            )
            conn.commit()
            return cur.lastrowid

    # ------------------------------------------------------------------ #
    #  Tests                                                              #
    # ------------------------------------------------------------------ #

    def get_or_create_test(self, test_name: str, time_limit: int) -> int:
        """Повертає id існуючого або нового запису тесту."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id FROM tests WHERE test_name = ?", (test_name,)
            ).fetchone()
            if row:
                return row["id"]
            cur = conn.execute(
                "INSERT INTO tests (test_name, time_limit) VALUES (?, ?)",
                (test_name, time_limit),
            )
            conn.commit()
            return cur.lastrowid

    # ------------------------------------------------------------------ #
    #  Results                                                            #
    # ------------------------------------------------------------------ #

    def save_result(
        self, user_id: int, test_id: int, score_percent: float
    ) -> None:
        """Зберігає результат проходження тесту."""
        with self._connect() as conn:
            conn.execute(
                """INSERT INTO results (user_id, test_id, score_percent, completed_at)
                   VALUES (?, ?, ?, ?)""",
                (user_id, test_id, round(score_percent, 2), datetime.now().isoformat()),
            )
            conn.commit()
        logger.info(
            "Result saved: user_id=%s test_id=%s score=%.1f%%",
            user_id, test_id, score_percent,
        )

    def get_user_results(self, chat_id: str, limit: int = 10) -> List[Dict]:
        """Повертає останні результати користувача."""
        with self._connect() as conn:
            rows = conn.execute(
                """SELECT t.test_name, r.score_percent, r.completed_at
                   FROM results r
                   JOIN users u ON r.user_id = u.id
                   JOIN tests t ON r.test_id = t.id
                   WHERE u.chat_id = ?
                   ORDER BY r.completed_at DESC
                   LIMIT ?""",
                (chat_id, limit),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_user_best(self, chat_id: str, test_name: str) -> Optional[float]:
        """Повертає найкращий результат користувача для конкретного тесту."""
        with self._connect() as conn:
            row = conn.execute(
                """SELECT MAX(r.score_percent)
                   FROM results r
                   JOIN users u ON r.user_id = u.id
                   JOIN tests t ON r.test_id = t.id
                   WHERE u.chat_id = ? AND t.test_name = ?""",
                (chat_id, test_name),
            ).fetchone()
        return row[0] if row and row[0] is not None else None
