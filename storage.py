import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
import os

# CHAT_DB lives at /data/chat_history.sqlite3 by default (see Dockerfile
# ENV). Once you attach a Storage Bucket as a volume mounted at /data
# (see README), this path is transparently backed by the bucket -- no
# extra sync step needed, nothing here has to know or care.
CHAT_DB = Path(os.environ.get("CHAT_DB", "/data/chat_history.sqlite3"))
CHAT_DB.parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def _connect():
    conn = sqlite3.connect(CHAT_DB)
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with _connect() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL
            )"""
        )


def log_message(role: str, content: str):
    with _connect() as conn:
        conn.execute(
            "INSERT INTO messages (ts, role, content) VALUES (?, ?, ?)",
            (time.time(), role, content),
        )


def load_recent(limit: int = 200):
    with _connect() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return list(reversed(rows))
