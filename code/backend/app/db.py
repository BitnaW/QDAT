"""SQLite database that keeps documents, codes and annotations between runs.

Everything lives in one file, by default code/backend/data/qdat.db. Set the
QDAT_DB_PATH environment variable to use another file. Nothing leaves the
computer.
"""

import os
import sqlite3
import threading
from array import array
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "qdat.db"

# Bump this and add a step in _migrate when the tables change.
SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    position  INTEGER PRIMARY KEY AUTOINCREMENT,
    id        TEXT NOT NULL UNIQUE,
    filename  TEXT NOT NULL,
    text      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sentences (
    document_id  TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    idx          INTEGER NOT NULL,
    text         TEXT NOT NULL,
    start_char   INTEGER NOT NULL,
    end_char     INTEGER NOT NULL,
    embedding    BLOB NOT NULL,
    PRIMARY KEY (document_id, idx)
);

CREATE TABLE IF NOT EXISTS codes (
    position         INTEGER PRIMARY KEY AUTOINCREMENT,
    id               TEXT NOT NULL UNIQUE,
    name             TEXT NOT NULL,
    description      TEXT,
    color            TEXT NOT NULL,
    parent_id        TEXT,
    is_ai_generated  INTEGER NOT NULL,
    created_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS annotations (
    position          INTEGER PRIMARY KEY AUTOINCREMENT,
    id                TEXT NOT NULL UNIQUE,
    document_id       TEXT NOT NULL,
    code_id           TEXT NOT NULL,
    start_char        INTEGER NOT NULL,
    end_char          INTEGER NOT NULL,
    selected_text     TEXT NOT NULL,
    confidence_score  REAL NOT NULL,
    is_ai_suggested   INTEGER NOT NULL,
    is_verified       INTEGER NOT NULL,
    notes             TEXT,
    created_at        TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_annotations_code ON annotations(code_id);
CREATE INDEX IF NOT EXISTS idx_annotations_document ON annotations(document_id);

-- Order in which documents were first annotated, used to group annotations.
CREATE TABLE IF NOT EXISTS annotation_document_order (
    document_id  TEXT PRIMARY KEY,
    position     INTEGER NOT NULL
);

-- Spans a person rejected, so autocoding does not suggest them again.
CREATE TABLE IF NOT EXISTS rejected_spans (
    code_id      TEXT NOT NULL,
    document_id  TEXT NOT NULL,
    start_char   INTEGER NOT NULL,
    end_char     INTEGER NOT NULL,
    PRIMARY KEY (code_id, document_id, start_char, end_char)
);

-- Memos about the project, a document or a code.
CREATE TABLE IF NOT EXISTS notes (
    position     INTEGER PRIMARY KEY AUTOINCREMENT,
    id           TEXT NOT NULL UNIQUE,
    target_type  TEXT NOT NULL,
    target_id    TEXT,
    title        TEXT NOT NULL,
    body         TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notes_target ON notes(target_type, target_id);

-- Small counters and settings, such as how many codes were ever created.
CREATE TABLE IF NOT EXISTS meta (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL
);
"""


def pack_vector(vector: list[float]) -> bytes:
    """Store a vector as raw 64-bit floats so it reloads exactly."""
    return array("d", vector).tobytes()


def unpack_vector(blob: bytes) -> list[float]:
    values = array("d")
    values.frombytes(blob)
    return values.tolist()


class Database:
    """One SQLite connection shared by the stores.

    FastAPI runs plain endpoints on worker threads, so every use of the
    connection goes through a lock.
    """

    def __init__(self, path: str | os.PathLike | None = ":memory:") -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._history = None
        with self.transaction() as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            if self.path != ":memory:":
                conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(_SCHEMA)
            self._migrate(conn)

    @classmethod
    def from_env(cls) -> "Database":
        """Open the file named by QDAT_DB_PATH, or the default file."""
        return cls(os.environ.get("QDAT_DB_PATH") or DEFAULT_DB_PATH)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Run statements as one unit: all are saved, or none if an error is raised."""
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except BaseException:
                self._conn.rollback()
                raise

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def get_meta(self, key: str, default: str | None = None) -> str | None:
        rows = self.query("SELECT value FROM meta WHERE key = ?", (key,))
        return rows[0]["value"] if rows else default

    def set_meta(self, conn: sqlite3.Connection, key: str, value: str) -> None:
        conn.execute(
            "INSERT INTO meta (key, value) VALUES (?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    @property
    def history(self):
        """Undo and redo for this database, created on first use."""
        if self._history is None:
            from app.history import History

            self._history = History(self)
        return self._history

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def _migrate(self, conn: sqlite3.Connection) -> None:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > SCHEMA_VERSION:
            raise RuntimeError(
                f"{self.path} was made by a newer QDAT (schema {version})"
            )
        if version < SCHEMA_VERSION:
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
