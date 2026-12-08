"""Undo and redo for every change saved in the database.

SQLite triggers write, for each row that is inserted, updated or deleted, the
SQL statement that reverses that change into a log table. One user action
(one HTTP request that changes data) becomes one step: a range of log entries.
Undoing a step runs its statements in reverse order. While they run, the
triggers log the statements that reverse *them*, and those become the step
that Redo replays. This is the technique described at
https://www.sqlite.org/undoredo.html.

The log and triggers are TEMP objects: they live only as long as the
connection, so nothing extra is saved in qdat.db and the history starts empty
each time the backend starts.
"""

from dataclasses import dataclass

from app.db import Database

# Tables whose changes can be undone. Every table holding user data is listed.
TRACKED_TABLES = (
    "documents",
    "sentences",
    "codes",
    "annotations",
    "annotation_document_order",
    "rejected_spans",
    "notes",
    "meta",
)

# How many steps Undo can go back. Older steps are forgotten.
MAX_STEPS = 100


@dataclass(frozen=True)
class Step:
    """One undoable action: the log entries first..last, and a short label."""

    first: int
    last: int
    label: str


class History:
    """Undo and redo stacks for one database."""

    def __init__(self, db: Database, max_steps: int = MAX_STEPS) -> None:
        self._db = db
        self._max_steps = max_steps
        self._undo: list[Step] = []
        self._redo: list[Step] = []
        with db.transaction() as conn:
            conn.execute(
                "CREATE TEMP TABLE IF NOT EXISTS undolog "
                "(seq INTEGER PRIMARY KEY AUTOINCREMENT, sql TEXT NOT NULL)"
            )
            conn.execute("DELETE FROM temp.undolog")
            for table in TRACKED_TABLES:
                self._install_triggers(conn, table)

    @staticmethod
    def _install_triggers(conn, table: str) -> None:
        columns = [row[1] for row in conn.execute(f"PRAGMA main.table_info({table})")]
        col_list = ", ".join(columns)
        old_values = "||','||".join(f"quote(OLD.{c})" for c in columns)
        assignments = "||','||".join(f"'{c}='||quote(OLD.{c})" for c in columns)
        conn.executescript(
            f"""
            DROP TRIGGER IF EXISTS temp.undo_{table}_insert;
            DROP TRIGGER IF EXISTS temp.undo_{table}_update;
            DROP TRIGGER IF EXISTS temp.undo_{table}_delete;
            CREATE TEMP TRIGGER undo_{table}_insert AFTER INSERT ON main.{table}
            BEGIN
                INSERT INTO undolog (sql)
                VALUES ('DELETE FROM main.{table} WHERE rowid='||NEW.rowid);
            END;
            CREATE TEMP TRIGGER undo_{table}_update AFTER UPDATE ON main.{table}
            BEGIN
                INSERT INTO undolog (sql)
                VALUES ('UPDATE main.{table} SET '||{assignments}||' WHERE rowid='||OLD.rowid);
            END;
            CREATE TEMP TRIGGER undo_{table}_delete BEFORE DELETE ON main.{table}
            BEGIN
                INSERT INTO undolog (sql)
                VALUES ('INSERT INTO main.{table} (rowid, {col_list}) VALUES ('||OLD.rowid||','||{old_values}||')');
            END;
            """
        )

    # Recording

    def mark(self) -> int:
        """Return the newest log entry now. Pass it to commit() after the change."""
        rows = self._db.query("SELECT COALESCE(MAX(seq), 0) AS seq FROM temp.undolog")
        return rows[0]["seq"]

    def commit(self, since: int, label: str) -> bool:
        """Turn the log entries written after `since` into one undo step.

        Returns False, and records nothing, when nothing was changed.
        """
        last = self.mark()
        if last <= since:
            return False
        self._undo.append(Step(since + 1, last, label))
        self._drop_steps(self._redo)
        self._redo.clear()
        del self._undo[: max(0, len(self._undo) - self._max_steps)]
        self._forget_unused_entries()
        return True

    # Undo and redo

    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> str | None:
        """Reverse the newest step. Returns its label, or None if there is none."""
        if not self._undo:
            return None
        step = self._undo.pop()
        self._redo.append(self._replay(step))
        return step.label

    def redo(self) -> str | None:
        """Repeat the step undone last. Returns its label, or None if there is none."""
        if not self._redo:
            return None
        step = self._redo.pop()
        self._undo.append(self._replay(step))
        return step.label

    def status(self) -> dict:
        """What Undo and Redo would do now, for the toolbar."""
        return {
            "can_undo": bool(self._undo),
            "can_redo": bool(self._redo),
            "undo_label": self._undo[-1].label if self._undo else None,
            "redo_label": self._redo[-1].label if self._redo else None,
        }

    def _replay(self, step: Step) -> Step:
        """Run a step's statements newest first, and return the step that reverses it."""
        with self._db.transaction() as conn:
            before = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) FROM temp.undolog"
            ).fetchone()[0]
            statements = [
                row[0]
                for row in conn.execute(
                    "SELECT sql FROM temp.undolog WHERE seq BETWEEN ? AND ? "
                    "ORDER BY seq DESC",
                    (step.first, step.last),
                )
            ]
            conn.execute(
                "DELETE FROM temp.undolog WHERE seq BETWEEN ? AND ?",
                (step.first, step.last),
            )
            # Rows come back in reverse order, so a sentence can return before
            # its document; check the foreign keys only at the end.
            conn.execute("PRAGMA defer_foreign_keys = ON")
            for sql in statements:
                conn.execute(sql)
            after = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) FROM temp.undolog"
            ).fetchone()[0]
        return Step(before + 1, after, step.label)

    # Housekeeping

    def _drop_steps(self, steps: list[Step]) -> None:
        if not steps:
            return
        with self._db.transaction() as conn:
            conn.executemany(
                "DELETE FROM temp.undolog WHERE seq BETWEEN ? AND ?",
                [(s.first, s.last) for s in steps],
            )

    def _forget_unused_entries(self) -> None:
        """Delete log entries older than every remaining step.

        Changes made outside a recorded action (for example by a script that
        uses the stores directly) leave entries that no step owns.
        """
        oldest = min(s.first for s in (*self._undo, *self._redo))
        with self._db.transaction() as conn:
            conn.execute("DELETE FROM temp.undolog WHERE seq < ?", (oldest,))
