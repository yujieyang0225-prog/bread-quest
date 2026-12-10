"""SQLite job registry: one row per canonical job, plus an append-only log of every check.

A job's current `status` is always the latest observation's status, so every claim about
whether a role is open can be traced back to a dated source in `observations`.
"""

import datetime as dt
import sqlite3
from pathlib import Path

from . import ws

DEFAULT_DB = ws.path("db")

# Never collapse these: each says how strong the evidence is that a role takes applications.
STATUSES = {
    "employer_live": "Listed in the employer's own ATS/careers feed with an apply route (form not submitted)",
    "employer_page_only": "Employer job page loads, but no apply route was found",
    "third_party_only": "Only seen on a job board (StepStone, BA, LinkedIn, ...); employer source not checked",
    "unknown": "Not found or not checked; NOT the same as closed",
    "removed": "Employer page returns 404/410 or the role is gone from the employer's own feed",
    "closed": "Employer says applications are closed, or the employer deadline has passed",
}
CATEGORIES = ("working_student", "research_assistant", "internship", "thesis", "ambiguous")
# shortlist ≥ 70 · candidate 50–69 · stretch 30–49 (kept for discovery) · lead = not triaged yet · excluded
TRIAGE = ("shortlist", "candidate", "stretch", "lead", "excluded")
USER_ACTIONS = ("none", "passed", "drafted", "applied", "interview", "offer", "rejected", "withdrawn", "closed")

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    key TEXT PRIMARY KEY,              -- employer-slug:req-id (or title slug when no req id)
    employer TEXT NOT NULL,
    title TEXT NOT NULL,
    req_id TEXT,
    category TEXT NOT NULL,
    city TEXT,
    area TEXT,                         -- home | commute | check | outside
    weekly_hours TEXT,
    official_url TEXT,
    apply_url TEXT,
    employer_posted_at TEXT,           -- only from the employer's own source
    board_posted_at TEXT,              -- job-board date; never shown as the employer's date
    deadline TEXT,
    deadline_src TEXT,
    first_seen_at TEXT NOT NULL,       -- when WE first saw it, not when it was published
    first_seen_src TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'unknown',
    status_checked_at TEXT,
    triage TEXT NOT NULL DEFAULT 'candidate',
    triage_reason TEXT,
    fit_score INTEGER,
    fit_notes TEXT,
    gaps TEXT,
    user_action TEXT NOT NULL DEFAULT 'none',
    application_file TEXT,
    notes TEXT,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_key TEXT NOT NULL REFERENCES jobs(key),
    observed_at TEXT NOT NULL,
    source TEXT NOT NULL,              -- e.g. recruitee-feed, workday-cxs, stepstone
    url TEXT,
    http_status INTEGER,
    status TEXT NOT NULL,
    evidence TEXT
);
CREATE TABLE IF NOT EXISTS deliveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sent_at TEXT NOT NULL,
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    message_id TEXT,
    verified INTEGER NOT NULL DEFAULT 0,  -- 1 only after the sent message was read back
    note TEXT
);
CREATE INDEX IF NOT EXISTS obs_job ON observations(job_key, observed_at);
CREATE TABLE IF NOT EXISTS source_runs (   -- one row per source per collection run or sweep query
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date TEXT NOT NULL,
    run_at TEXT NOT NULL,
    source TEXT NOT NULL,              -- feed id, 'ba', or 'websearch:<query id>'
    employer TEXT,
    ok INTEGER NOT NULL,
    postings INTEGER NOT NULL,         -- postings the feed returned / search results examined
    new_roles INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
CREATE INDEX IF NOT EXISTS runs_date ON source_runs(run_date, source);
CREATE TABLE IF NOT EXISTS sweep_hits (    -- every search result the sweep recorded, whatever the outcome
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hit_date TEXT NOT NULL,
    query_id TEXT NOT NULL,
    job_key TEXT,                      -- NULL when excluded
    result TEXT NOT NULL,              -- new | matched | excluded
    url TEXT,
    note TEXT
);
CREATE TABLE IF NOT EXISTS discoveries (   -- job boards found by the search sweep
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    found_at TEXT NOT NULL,
    kind TEXT NOT NULL,
    ident TEXT NOT NULL,               -- board / slug / company / workday url
    employer TEXT,
    via TEXT,                          -- websearch query id or URL
    action TEXT NOT NULL,              -- added | already_tracked | probe_failed | no_matching_roles
    note TEXT
);
"""

JOB_FIELDS = (
    "employer", "title", "req_id", "category", "city", "area", "weekly_hours", "official_url",
    "apply_url", "employer_posted_at", "board_posted_at", "deadline", "deadline_src",
    "first_seen_at", "first_seen_src", "triage", "triage_reason", "fit_score", "fit_notes",
    "gaps", "user_action", "application_file", "notes", "lane", "feed_id", "feed_ref", "source_url", "doc_lang", "doc_lang_why")

# Columns added after the first schema; connect() adds them to older databases.
ADDED_COLUMNS = {
    "lane": "TEXT",          # engineering | ai_data
    "feed_id": "TEXT",       # source that lists the job, e.g. greenhouse:agilerobotsse
    "feed_ref": "TEXT",      # id inside that feed
    "source_url": "TEXT",    # where it was found (board URL if not from the employer)
    "doc_lang": "TEXT",      # document fork: DE | MIXED | EN (doclang.recommend, or the candidate's choice)
    "doc_lang_why": "TEXT",
}


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def connect(path: Path = DEFAULT_DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    have = {r["name"] for r in con.execute("PRAGMA table_info(jobs)")}
    for col, kind in ADDED_COLUMNS.items():
        if col not in have:
            con.execute(f"ALTER TABLE jobs ADD COLUMN {col} {kind}")
    return con


def _check(field: str, value, allowed) -> None:
    if value is not None and value not in allowed:
        raise ValueError(f"{field}={value!r}; expected one of {sorted(allowed)}")


def upsert_job(con: sqlite3.Connection, key: str, **fields) -> None:
    """Insert or update a job. first_seen_* is kept from the first insert."""
    unknown = set(fields) - set(JOB_FIELDS)
    if unknown:
        raise ValueError(f"unknown job fields: {sorted(unknown)}")
    _check("category", fields.get("category"), CATEGORIES)
    _check("triage", fields.get("triage"), TRIAGE)
    _check("user_action", fields.get("user_action"), USER_ACTIONS)
    _check("doc_lang", fields.get("doc_lang"), ("DE", "MIXED", "EN"))
    existing = con.execute("SELECT 1 FROM jobs WHERE key = ?", (key,)).fetchone()
    if existing:
        fields = {k: v for k, v in fields.items() if k not in ("first_seen_at", "first_seen_src")}
        if fields:
            sets = ", ".join(f"{k} = ?" for k in fields)
            con.execute(f"UPDATE jobs SET {sets}, updated_at = ? WHERE key = ?",
                        (*fields.values(), now(), key))
    else:
        for required in ("employer", "title", "category", "first_seen_at", "first_seen_src"):
            if not fields.get(required):
                raise ValueError(f"new job {key} needs {required}")
        cols = ["key", *fields, "updated_at"]
        con.execute(f"INSERT INTO jobs ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
                    (key, *fields.values(), now()))


def observe(con: sqlite3.Connection, key: str, status: str, source: str, url: str | None = None,
            evidence: str | None = None, http_status: int | None = None,
            observed_at: str | None = None) -> None:
    """Log one check and make it the job's current status if it is the newest."""
    _check("status", status, STATUSES)
    observed_at = observed_at or now()
    con.execute(
        "INSERT INTO observations (job_key, observed_at, source, url, http_status, status, evidence)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (key, observed_at, source, url, http_status, status, evidence))
    con.execute(
        "UPDATE jobs SET status = ?, status_checked_at = ?, updated_at = ?"
        " WHERE key = ? AND (status_checked_at IS NULL OR status_checked_at <= ?)",
        (status, observed_at, now(), key, observed_at))


def touch(con: sqlite3.Connection, key: str, status: str, source: str, url: str | None = None,
          evidence: str | None = None) -> bool:
    """Daily re-sighting: log an observation only when the status changes, else bump the check time.
    Returns True when a new observation was logged."""
    row = con.execute("SELECT status FROM jobs WHERE key = ?", (key,)).fetchone()
    if row and row["status"] == status:
        con.execute("UPDATE jobs SET status_checked_at = ? WHERE key = ?", (now(), key))
        return False
    observe(con, key, status, source, url, evidence)
    return True


def merge(con: sqlite3.Connection, dup_key: str, into_key: str) -> None:
    """Fold a duplicate (e.g. the German BA copy of an English employer posting) into the kept job."""
    if dup_key == into_key:
        raise ValueError("cannot merge a job into itself")
    dup = con.execute("SELECT * FROM jobs WHERE key = ?", (dup_key,)).fetchone()
    keep = con.execute("SELECT * FROM jobs WHERE key = ?", (into_key,)).fetchone()
    if not dup or not keep:
        raise ValueError(f"unknown key: {dup_key if not dup else into_key}")
    fill = {f: dup[f] for f in ("req_id", "official_url", "apply_url", "employer_posted_at", "board_posted_at",
                                "deadline", "deadline_src", "feed_id", "feed_ref", "lane", "weekly_hours")
            if dup[f] and not keep[f]}
    if dup["first_seen_at"] < keep["first_seen_at"]:
        con.execute("UPDATE jobs SET first_seen_at = ?, first_seen_src = ? WHERE key = ?",
                    (dup["first_seen_at"], dup["first_seen_src"], into_key))
    con.execute("UPDATE observations SET job_key = ? WHERE job_key = ?", (into_key, dup_key))
    con.execute("UPDATE jobs SET triage = 'excluded', triage_reason = ?, feed_id = NULL, feed_ref = NULL, updated_at = ?"
                " WHERE key = ?", (f"Duplicate of {into_key}", now(), dup_key))
    if fill:
        upsert_job(con, into_key, **fill)
    latest = con.execute("SELECT status, observed_at FROM observations WHERE job_key = ? ORDER BY observed_at DESC LIMIT 1",
                         (into_key,)).fetchone()
    if latest:
        con.execute("UPDATE jobs SET status = ?, status_checked_at = ? WHERE key = ?", (latest[0], latest[1], into_key))


def log_delivery(con: sqlite3.Connection, recipient: str, subject: str, message_id: str | None,
                 verified: bool, note: str | None = None) -> None:
    con.execute(
        "INSERT INTO deliveries (sent_at, recipient, subject, message_id, verified, note)"
        " VALUES (?, ?, ?, ?, ?, ?)", (now(), recipient, subject, message_id, int(verified), note))


def record_source_run(con: sqlite3.Connection, run_date: str, source: str, ok: bool, postings: int,
                      new_roles: int = 0, employer: str | None = None, error: str | None = None) -> None:
    con.execute("INSERT INTO source_runs (run_date, run_at, source, employer, ok, postings, new_roles, error)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (run_date, now(), source, employer, int(ok), postings, new_roles, error))


def record_discovery(con: sqlite3.Connection, kind: str, ident: str, employer: str | None, via: str | None,
                     action: str, note: str | None = None) -> None:
    con.execute("INSERT INTO discoveries (found_at, kind, ident, employer, via, action, note) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (now(), kind, ident, employer, via, action, note))
