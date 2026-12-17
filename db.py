import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

# tasks.db lives next to this file unless TASKS_DB points somewhere else (used by the tests)
DB_PATH = os.environ.get("TASKS_DB", str(Path(__file__).parent / "tasks.db"))

SEED_TASKS = [
    ("Buy milk", 0),
    ("Read the SQLite docs", 0),
    ("Push week 3 to GitHub", 0),
]


@contextmanager
def get_connection():
    """Open the database, commit if the block succeeds, roll back if it raises, always close."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db():
    """Create the tasks table if it's missing and seed it only when it's empty."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id    INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT    NOT NULL,
                done  INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
            )
            """
        )
        # speeds up GET /tasks?done=... once the table grows
        conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_done ON tasks (done)")

        # the count check and the three inserts run in one transaction (the `with conn` block),
        # so a crash halfway through can never leave one or two seed rows behind
        count = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        if count == 0:
            conn.executemany("INSERT INTO tasks (title, done) VALUES (?, ?)", SEED_TASKS)
