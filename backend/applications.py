"""Local review queue. A status update never submits an application."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, HttpUrl

from backend.database import DATABASE_PATH

router = APIRouter(prefix="/applications", tags=["Applications"])

# Editing approved text reopens review. Submitted copies remain read-only.
TRANSITIONS = {
    "Draft": ["Approved", "Declined"],
    "Declined": ["Draft"],
    "Approved": ["Draft", "Applied"],
    "Applied": ["Interview", "Offer", "Rejected", "Withdrawn"],
    "Interview": ["Offer", "Rejected", "Withdrawn"],
    "Offer": ["Accepted", "Declined offer"],
    "Accepted": [], "Rejected": [], "Withdrawn": [], "Declined offer": [],
}


@contextmanager
def database():
    db = sqlite3.connect(DATABASE_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


with database() as db:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS tracked_applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            location TEXT NOT NULL,
            letter TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Draft',
            version INTEGER NOT NULL DEFAULT 1,
            updated TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS application_events (
            id INTEGER PRIMARY KEY,
            application_id INTEGER NOT NULL REFERENCES tracked_applications(id) ON DELETE CASCADE,
            action TEXT NOT NULL,
            occurred TEXT NOT NULL
        );
    """)


class Vacancy(BaseModel):
    url: HttpUrl
    title: str = Field(min_length=1, max_length=500)
    company: str = Field(min_length=1, max_length=200)
    location: str = Field(max_length=4000)
    letter: str = Field(default="", max_length=20000)


class Change(BaseModel):
    version: int = Field(ge=1)
    status: str
    letter: str = Field(max_length=20000)


def get_row(db, item_id):
    row = db.execute("SELECT * FROM tracked_applications WHERE id=?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "This application no longer exists.")
    return row


def snapshot(db, row):
    events = db.execute(
        "SELECT action, occurred FROM application_events WHERE application_id=? ORDER BY id DESC",
        (row["id"],),
    )
    return {**dict(row), "history": [dict(e) for e in events], "next": TRANSITIONS[row["status"]]}


def record(db, item_id, action, now):
    db.execute("INSERT INTO application_events(application_id,action,occurred) VALUES (?,?,?)",
               (item_id, action, now))
    return snapshot(db, get_row(db, item_id))


@router.get("")
def list_applications():
    with database() as db:
        db.execute("BEGIN")
        rows = db.execute("SELECT * FROM tracked_applications ORDER BY updated DESC")
        return [snapshot(db, row) for row in rows]


@router.post("", status_code=201)
def track(job: Vacancy):
    if job.url.scheme != "https":
        raise HTTPException(422, "Use an HTTPS vacancy link.")
    now = datetime.now(timezone.utc).isoformat()
    with database() as db:
        cursor = db.execute("""
            INSERT INTO tracked_applications(url,title,company,location,letter,updated)
            VALUES (?,?,?,?,?,?) ON CONFLICT(url) DO NOTHING
        """, (str(job.url), job.title, job.company, job.location, job.letter, now))
        if not cursor.rowcount:
            raise HTTPException(409, "Already tracked. Your saved draft was kept. Open Applications to edit it.")
        return record(db, cursor.lastrowid, "Draft saved", now)


@router.put("/{item_id}")
def update(item_id: int, change: Change):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = get_row(db, item_id)
        if row["version"] != change.version:
            raise HTTPException(409, "Changed elsewhere. Copy your edits and reload the tracker.")
        old, new = row["status"], change.status
        if new != old and new not in TRANSITIONS[old]:
            raise HTTPException(409, "This status change is unavailable.")
        edited = change.letter != row["letter"]
        if edited and (old != "Draft" or new != "Draft"):
            raise HTTPException(409, "Save edits as a draft before approval.")
        if old == new and not edited:
            return snapshot(db, row)
        if new == "Approved" and not change.letter.strip():
            raise HTTPException(422, "Add a cover letter before approving.")
        now = datetime.now(timezone.utc).isoformat()
        db.execute("""UPDATE tracked_applications SET letter=?,status=?,updated=?,
                      version=version+1 WHERE id=?""", (change.letter, new, now, item_id))
        return record(db, item_id, "Draft edited" if edited else new, now)


@router.delete("/{item_id}")
def remove(item_id: int, version: int):
    with database() as db:
        deleted = db.execute("DELETE FROM tracked_applications WHERE id=? AND version=?",
                             (item_id, version))
        if not deleted.rowcount:
            raise HTTPException(409, "Application changed or removed. Reload first.")
    return {"removed": True}
