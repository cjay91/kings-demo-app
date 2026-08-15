"""Call-log store backing the analytics dashboard (proposal Section 8).

Replaces the old mock e-Channelling DB entirely -- the AI no longer does any
booking/channelling lookups (see tools.py), so there's nothing left to mock
there. What agent.py needs to persist now is call activity: every call gets
a `calls` row (language, final outcome) and each bucket/tool firing during
the call gets a `call_events` row, so the dashboard can aggregate real
numbers instead of showing fabricated ones.

Known limitation (documented in README): this is a local SQLite file.
`agent.py` (LiveKit Cloud Agents) and the token-serving API (Vercel) are
different processes on different infrastructure once deployed, so a "live"
dashboard reading real call data only fully works in local dev, where both
processes share this file on the same machine.
"""

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "hospital.db"

# Every call lands in exactly one of these once it ends -- mirrors the
# proposal's "every call is classified into exactly one of three buckets"
# (Section 4.1), plus "missed" for calls turned away by the concurrency
# ceiling (see agent.py's MAX_CONCURRENT) and "emergency" broken out from
# "safeguarded" since it's the most safety-critical bucket to see on its own
# in the dashboard.
OUTCOMES = ("contained", "routed", "safeguarded", "emergency", "missed")
LANGUAGES = ("en", "si", "ta")

SCHEMA = """
CREATE TABLE IF NOT EXISTS calls (
    call_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    language TEXT NOT NULL,
    outcome TEXT,
    routed_to TEXT
);

CREATE TABLE IF NOT EXISTS call_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    call_id TEXT NOT NULL REFERENCES calls(call_id),
    ts TEXT NOT NULL,
    event_type TEXT NOT NULL,
    detail TEXT
);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(reset: bool = False):
    with get_conn() as conn:
        if reset:
            # Drop-and-recreate rather than rely on IF NOT EXISTS -- same
            # reasoning as the schema this replaced: a table created under
            # an older schema version would otherwise silently keep its old
            # columns forever. Children (call_events) first for the FK.
            conn.executescript("DROP TABLE IF EXISTS call_events; DROP TABLE IF EXISTS calls;")
        conn.executescript(SCHEMA)


def new_call_id() -> str:
    return uuid.uuid4().hex[:12]


def now() -> str:
    """SQLite datetime()-comparable timestamp string, so values written here
    sort/compare correctly against `datetime('now', ...)` in the aggregate
    queries below."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def start_call(call_id: str, started_at: str, language: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO calls (call_id, started_at, language) VALUES (?, ?, ?)",
            (call_id, started_at, language),
        )


def log_event(call_id: str, ts: str, event_type: str, detail: str = "") -> None:
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO call_events (call_id, ts, event_type, detail) VALUES (?, ?, ?, ?)",
            (call_id, ts, event_type, detail),
        )


def end_call(call_id: str, ended_at: str, outcome: str, routed_to: str | None = None) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE calls SET ended_at = ?, outcome = ?, routed_to = ? WHERE call_id = ?",
            (ended_at, outcome, routed_to, call_id),
        )


def log_missed_call(ts: str, language: str) -> None:
    """A call turned away outright by the concurrency ceiling (see
    agent.py's MAX_CONCURRENT) never gets a normal start_call()/end_call()
    pair -- it's recorded directly as a single closed row so the dashboard's
    missed-call panel (proposal Section 8) has something real to show,
    standing in for calls that would ring through to the existing human
    queue past the real ~30-channel ceiling (Section 9)."""
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO calls (call_id, started_at, ended_at, language, outcome) "
            "VALUES (?, ?, ?, ?, 'missed')",
            (new_call_id(), ts, ts, language),
        )


def active_call_count() -> int:
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM calls WHERE ended_at IS NULL").fetchone()
        return row["n"]


def call_volumes_by_hour(hours: int = 24) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT strftime('%Y-%m-%d %H:00', started_at) AS hour, COUNT(*) AS count
            FROM calls
            WHERE started_at >= datetime('now', ?)
            GROUP BY hour
            ORDER BY hour
            """,
            (f"-{hours} hours",),
        ).fetchall()
        return [dict(r) for r in rows]


def language_mix() -> dict[str, int]:
    with get_conn() as conn:
        rows = conn.execute("SELECT language, COUNT(*) AS count FROM calls GROUP BY language").fetchall()
    counts = {lang: 0 for lang in LANGUAGES}
    counts.update({r["language"]: r["count"] for r in rows})
    return counts


def intent_distribution() -> dict[str, int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT event_type, COUNT(*) AS count FROM call_events GROUP BY event_type"
        ).fetchall()
        return {r["event_type"]: r["count"] for r in rows}


def outcome_summary() -> dict[str, int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT outcome, COUNT(*) AS count FROM calls WHERE outcome IS NOT NULL GROUP BY outcome"
        ).fetchall()
    counts = {outcome: 0 for outcome in OUTCOMES}
    counts.update({r["outcome"]: r["count"] for r in rows})
    return counts


def missed_calls_by_hour(hours: int = 24) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT strftime('%Y-%m-%d %H:00', started_at) AS hour, COUNT(*) AS count
            FROM calls
            WHERE outcome = 'missed' AND started_at >= datetime('now', ?)
            GROUP BY hour
            ORDER BY hour
            """,
            (f"-{hours} hours",),
        ).fetchall()
        return [dict(r) for r in rows]


def get_call(call_id: str) -> dict | None:
    """Looked up by the frontend after a call ends (see useVoiceAgent.js) to
    show a final outcome badge -- call_id is the LiveKit room name, which the
    frontend already receives back from the token endpoint, so no new
    plumbing is needed to correlate a browser session with its DB row."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT call_id, started_at, ended_at, language, outcome, routed_to "
            "FROM calls WHERE call_id = ?",
            (call_id,),
        ).fetchone()
        return dict(row) if row else None


def recent_calls(limit: int = 20) -> list[dict]:
    """Stands in for the proposal's "caller history" panel. Real
    repeat-caller tracking needs a stable caller identifier (phone/ANI from
    the PBX); this demo has no telephony layer and no persisted caller
    identity (see useVoiceAgent.js -- every connect() gets a fresh,
    unlinked id), so this deliberately shows recent call activity rather
    than pretending to track repeat callers it can't actually identify."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT call_id, started_at, ended_at, language, outcome, routed_to "
            "FROM calls ORDER BY started_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


if __name__ == "__main__":
    init_db()
    print(f"Initialized schema at {DB_PATH}")
