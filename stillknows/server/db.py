"""SQLite storage. Every student-owned table cascades from students, so deletion is complete."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from stillknows.contracts import SkillState

SCHEMA = """
CREATE TABLE IF NOT EXISTS students (
    id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    created_t REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    question_id TEXT NOT NULL,
    skill_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    t_days REAL NOT NULL,
    answer TEXT NOT NULL,
    correct REAL NOT NULL,
    confidence REAL NOT NULL,
    jol REAL NOT NULL,
    response_s REAL NOT NULL,
    assisted INTEGER NOT NULL,
    misconception TEXT,
    grader TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS attempts_student ON attempts(student_id);
CREATE TABLE IF NOT EXISTS skill_states (
    student_id TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    skill_id TEXT NOT NULL,
    half_life_days REAL NOT NULL,
    last_t_days REAL NOT NULL,
    n_attempts INTEGER NOT NULL,
    n_correct REAL NOT NULL,
    misconceptions TEXT NOT NULL,
    PRIMARY KEY (student_id, skill_id)
);
-- The one question the server last served to each student.
CREATE TABLE IF NOT EXISTS served (
    student_id TEXT PRIMARY KEY REFERENCES students(id) ON DELETE CASCADE,
    question_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    served_t REAL NOT NULL,
    attempts_made INTEGER NOT NULL DEFAULT 0,
    hints_used INTEGER NOT NULL DEFAULT 0,
    first_correct REAL
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value REAL NOT NULL);
"""


def hash_token(token: str) -> str:
    # Tokens are 256 random bits, so a fast unsalted hash is enough.
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class Database:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._ready = False

    @contextmanager
    def connect(self, write: bool = False):
        """One transaction. write=True takes the write lock up front to avoid races."""
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA secure_delete = ON")  # overwrite deleted rows on disk
            if not self._ready:
                conn.executescript(SCHEMA)
                self._ready = True
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield conn
            except BaseException:
                conn.execute("ROLLBACK")
                raise
            conn.execute("COMMIT")
        finally:
            conn.close()


def clock_offset(conn: sqlite3.Connection) -> float:
    row = conn.execute("SELECT value FROM meta WHERE key = 'offset_days'").fetchone()
    return row["value"] if row else 0.0


def advance_clock(conn: sqlite3.Connection, days: float) -> float:
    total = clock_offset(conn) + days
    conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('offset_days', ?)", (total,))
    return total


def load_states(conn: sqlite3.Connection, student_id: str) -> dict[str, SkillState]:
    rows = conn.execute("SELECT * FROM skill_states WHERE student_id = ?", (student_id,))
    return {
        r["skill_id"]: SkillState(
            skill_id=r["skill_id"], half_life_days=r["half_life_days"],
            last_t_days=r["last_t_days"], n_attempts=r["n_attempts"],
            n_correct=r["n_correct"], misconceptions=json.loads(r["misconceptions"]),
        )
        for r in rows
    }


def save_state(conn: sqlite3.Connection, student_id: str, s: SkillState) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO skill_states VALUES (?, ?, ?, ?, ?, ?, ?)",
        (student_id, s.skill_id, float(s.half_life_days), float(s.last_t_days),
         int(s.n_attempts), float(s.n_correct), json.dumps(list(s.misconceptions))),
    )


def load_attempts(conn: sqlite3.Connection, student_id: str) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM attempts WHERE student_id = ? ORDER BY t_days, id", (student_id,)
    ).fetchall()
