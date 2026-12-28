"""Daily discovery for the local CareerPilot server."""
import asyncio
import logging
import sqlite3
import time
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.database import DATABASE_PATH
from backend.recommendations import recommendations, refresh

log = logging.getLogger(__name__)


@contextmanager
def connect():
    db = sqlite3.connect(DATABASE_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def setup():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS discovery_schedule (
            id INTEGER PRIMARY KEY, enabled INTEGER, clock TEXT, last_day TEXT
        );
        INSERT OR IGNORE INTO discovery_schedule VALUES(1,0,'17:00','');
        CREATE TABLE IF NOT EXISTS discovery_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, started REAL, source TEXT,
            state TEXT, detail TEXT, total INTEGER, offered INTEGER, added INTEGER
        );
        """)


class Schedule(BaseModel):
    enabled: bool
    clock: str = Field(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")


def reserve(manual=False, now=None):
    now = now or datetime.now()
    day = now.date().isoformat()
    with connect() as db:
        db.execute("BEGIN IMMEDIATE")
        rule = db.execute("SELECT * FROM discovery_schedule WHERE id=1").fetchone()
        db.execute("""UPDATE discovery_runs SET state='Interrupted',
                    detail='Run timed out or the server stopped. Try Run now.'
                    WHERE state='Running' AND started<?""", (time.time()-1200,))
        if not manual and (not rule["enabled"] or rule["last_day"] >= day
                           or now.strftime("%H:%M") < rule["clock"]):
            return None
        if db.execute("SELECT 1 FROM discovery_runs WHERE state='Running'").fetchone():
            return None
        if not manual:
            db.execute("UPDATE discovery_schedule SET last_day=? WHERE id=1", (day,))
        run = db.execute("""INSERT INTO discovery_runs(started,source,state,detail)
                         VALUES(?,?,'Running','Refreshing recommendations…')""",
                         (time.time(), "Manual" if manual else "Daily")).lastrowid
        db.execute("DELETE FROM discovery_runs WHERE id<=?", (run-30,))
        return run


def execute(run):
    total = offered = added = None
    state, detail = "Failed", "Refresh failed. Check the backend terminal."
    try:
        previous = {j["url"] for j in recommendations()["jobs"]}
        jobs = refresh()["jobs"]
        total = len(jobs)
        added = len({j["url"] for j in jobs} - previous)
        offered = sum(j["status"] == "Offered" for j in jobs)
        unavailable = sum(j["status"] == "Check unavailable" for j in jobs)
        state = "Completed"
        detail = f"{unavailable} sponsorship checks unavailable." if unavailable else ""
    except HTTPException as exc:
        detail = str(exc.detail)
    except Exception:
        log.exception("Discovery failed")
    with connect() as db:
        db.execute("""UPDATE discovery_runs SET state=?,detail=?,total=?,offered=?,added=?
                     WHERE id=? AND state='Running'""", (state,detail,total,offered,added,run))


async def scheduler():
    while True:
        try:
            run = await asyncio.to_thread(reserve)
            if run:
                await asyncio.to_thread(execute, run)
        except Exception:
            log.exception("Scheduler tick failed")
        await asyncio.sleep(20)


@asynccontextmanager
async def lifespan(app):
    setup()
    task = asyncio.create_task(scheduler())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


router = APIRouter(prefix="/discovery", tags=["Discovery"], lifespan=lifespan)


@router.get("")
def read():
    with connect() as db:
        db.execute("BEGIN")
        rule = db.execute("SELECT * FROM discovery_schedule WHERE id=1").fetchone()
        rows = db.execute("SELECT * FROM discovery_runs ORDER BY id DESC LIMIT 30")
        return {"enabled": bool(rule["enabled"]), "clock": rule["clock"],
                "last_day": rule["last_day"], "server": datetime.now().astimezone().strftime("%H:%M %Z"),
                "runs": [dict(r) for r in rows]}


@router.put("")
def save(rule: Schedule):
    with connect() as db:
        db.execute("UPDATE discovery_schedule SET enabled=?,clock=? WHERE id=1",
                   (rule.enabled, rule.clock))
    return read()


@router.post("/run", status_code=202)
async def start():
    run = await asyncio.to_thread(reserve, True)
    if not run:
        raise HTTPException(409, "Discovery is already running.")
    task = asyncio.create_task(asyncio.to_thread(execute, run))
    active.add(task)
    task.add_done_callback(active.discard)
    return {"id": run}


active = set()
