"""Notes (memos) about the project, a document or a code.

Notes are read from and written to SQLite directly, so undo and redo need no
extra reload. A note whose document or code was deleted is hidden rather than
deleted, so undoing the delete brings the note back with it.
"""

import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api")

TargetType = Literal["project", "document", "code"]


class NoteCreate(BaseModel):
    target_type: TargetType = "project"
    target_id: str | None = None
    title: str = Field(default="", max_length=200)
    body: str = Field(default="", max_length=100_000)


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = Field(default=None, max_length=100_000)


class NoteOut(BaseModel):
    id: str
    target_type: TargetType
    target_id: str | None
    target_name: str
    title: str
    body: str
    created_at: str
    updated_at: str


def _db(request: Request):
    return request.app.state.store.db


def note_counts_by_document(request: Request) -> dict[str, int]:
    """Number of notes about each document, in one query."""
    rows = _db(request).query(
        "SELECT target_id, COUNT(*) AS n FROM notes "
        "WHERE target_type = 'document' GROUP BY target_id"
    )
    return {r["target_id"]: r["n"] for r in rows}


def _target_name(request: Request, target_type: str, target_id: str | None) -> str | None:
    """Name of what the note is about, or None if that no longer exists."""
    if target_type == "project":
        return "Project"
    if target_type == "document":
        doc = request.app.state.store.get_document(target_id) if target_id else None
        return doc.filename if doc else None
    code = request.app.state.coding_store.get_code(target_id) if target_id else None
    return code.name if code else None


def _out(request: Request, row) -> NoteOut | None:
    name = _target_name(request, row["target_type"], row["target_id"])
    if name is None:
        return None
    return NoteOut(
        id=row["id"],
        target_type=row["target_type"],
        target_id=row["target_id"],
        target_name=name,
        title=row["title"],
        body=row["body"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _get_row(request: Request, note_id: str):
    rows = _db(request).query("SELECT * FROM notes WHERE id = ?", (note_id,))
    if not rows or _out(request, rows[0]) is None:
        raise HTTPException(status_code=404, detail="Note not found")
    return rows[0]


def list_notes_for(request: Request, target_type: str | None = None, target_id: str | None = None) -> list[NoteOut]:
    sql, params = "SELECT * FROM notes", []
    if target_type is not None:
        sql += " WHERE target_type = ?"
        params.append(target_type)
        if target_id is not None:
            sql += " AND target_id = ?"
            params.append(target_id)
    sql += " ORDER BY updated_at DESC, position DESC"
    notes = (_out(request, row) for row in _db(request).query(sql, tuple(params)))
    return [note for note in notes if note is not None]


@router.get("/notes")
def list_notes(request: Request, target_type: TargetType | None = None, target_id: str | None = None) -> list[NoteOut]:
    """Return notes, newest first, optionally only those about one thing."""
    return list_notes_for(request, target_type, target_id)


@router.post("/notes", status_code=201)
def create_note(request: Request, body: NoteCreate) -> NoteOut:
    target_id = None if body.target_type == "project" else body.target_id
    if _target_name(request, body.target_type, target_id) is None:
        raise HTTPException(status_code=404, detail=f"Unknown {body.target_type}")
    now = datetime.now(timezone.utc).isoformat()
    note_id = uuid.uuid4().hex
    with _db(request).transaction() as conn:
        conn.execute(
            "INSERT INTO notes (id, target_type, target_id, title, body, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (note_id, body.target_type, target_id, body.title.strip(), body.body, now, now),
        )
    return _out(request, _get_row(request, note_id))


@router.patch("/notes/{note_id}")
def update_note(request: Request, note_id: str, body: NoteUpdate) -> NoteOut:
    row = _get_row(request, note_id)
    title = row["title"] if body.title is None else body.title.strip()
    text = row["body"] if body.body is None else body.body
    if (title, text) != (row["title"], row["body"]):
        with _db(request).transaction() as conn:
            conn.execute(
                "UPDATE notes SET title = ?, body = ?, updated_at = ? WHERE id = ?",
                (title, text, datetime.now(timezone.utc).isoformat(), note_id),
            )
    return _out(request, _get_row(request, note_id))


@router.delete("/notes/{note_id}", status_code=204)
def delete_note(request: Request, note_id: str) -> None:
    _get_row(request, note_id)
    with _db(request).transaction() as conn:
        conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
