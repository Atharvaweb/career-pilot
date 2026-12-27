import asyncio
import json
import logging
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, HTTPException

from backend.database import DATABASE_PATH, get_profile, initialise_database
from backend.hybrid_classifier import analyse_sponsorship

router = APIRouter(prefix="/recommendations", tags=["Recommendations"])
refresh_lock = Lock()
log = logging.getLogger(__name__)
names = {"monzo": "Monzo", "grafanalabs": "Grafana Labs", "cloudflare": "Cloudflare"}

initialise_database()
with closing(sqlite3.connect(DATABASE_PATH)) as db:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS recommendation_cache (
            id INTEGER PRIMARY KEY, payload TEXT NOT NULL
        );
        CREATE TRIGGER IF NOT EXISTS invalidate_matches_on_update
        AFTER UPDATE ON candidate_profiles BEGIN
            DELETE FROM recommendation_cache;
        END;
        CREATE TRIGGER IF NOT EXISTS invalidate_matches_on_delete
        AFTER DELETE ON candidate_profiles BEGIN
            DELETE FROM recommendation_cache;
        END;
        CREATE TRIGGER IF NOT EXISTS invalidate_matches_on_insert
        AFTER INSERT ON candidate_profiles BEGIN
            DELETE FROM recommendation_cache;
        END;
    """)


@router.get("")
def recommendations():
    with closing(sqlite3.connect(DATABASE_PATH)) as db:
        row = db.execute("SELECT payload FROM recommendation_cache WHERE id=1").fetchone()
    return json.loads(row[0]) if row else {"jobs": [], "updated": None}


def run_worker(profile):
    # Keep model memory out of the long-running FastAPI process.
    result = subprocess.run(
        [sys.executable, "-m", "backend.rank_worker"],
        cwd=Path(__file__).resolve().parents[1],
        input=json.dumps(profile).encode(), stdout=subprocess.PIPE,
        timeout=240, check=True,
    )
    for line in reversed(result.stdout.splitlines()):
        if line.startswith(b"RESULT "):
            return json.loads(line[7:])
    raise ValueError("No ranking result")


async def make_cards(ranked):
    cards = []
    for job in ranked:
        description = job["description"]
        status, evidence = "Check unavailable", None
        if description.strip():
            try:
                result = await asyncio.wait_for(analyse_sponsorship(description), timeout=30)
                status = result["status"]
                evidence = result.get("evidence")
                if not isinstance(evidence, str) or not evidence.strip() or evidence not in description:
                    status, evidence = "Unconfirmed", None
            except Exception:
                log.exception("Could not check sponsorship for %s", job["url"])
        cards.append({
            "rank": len(cards) + 1, "company": names.get(job["company"], job["company"]),
            "title": job["title"], "location": job["location"], "url": job["url"],
            "skills": job["matched_skills"], "status": status, "evidence": evidence,
        })
    return cards


@router.post("/refresh")
def refresh():
    if not refresh_lock.acquire(blocking=False):
        raise HTTPException(409, "A refresh is already running. Try again shortly.")
    try:
        saved = get_profile()
        if not saved:
            raise HTTPException(409, "Upload a CV before refreshing recommendations.")
        ranked = run_worker(saved["profile"])
        cards = asyncio.run(make_cards(ranked))
        payload = {"updated": datetime.now(timezone.utc).isoformat(), "jobs": cards}
        with closing(sqlite3.connect(DATABASE_PATH)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if get_profile() != saved:
                raise HTTPException(409, "Your profile changed. Refresh again.")
            db.execute("INSERT OR REPLACE INTO recommendation_cache VALUES (1, ?)",
                       (json.dumps(payload),))
        return payload
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        log.exception("Ranking failed")
        raise HTTPException(503, "Could not refresh all sources. Check the backend terminal.") from exc
    finally:
        refresh_lock.release()
