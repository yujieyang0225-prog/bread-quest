"""Networking and referrals (B3): who you contacted, how far it went, and whether referrals get more interviews.

Stages, in order: request → connected → coffee_chat → referral → interview → offer.
Ends: ignored (no answer to a request after IGNORE_DAYS), declined, closed (you stopped).
The agent drafts messages; you send them yourself. Nothing here sends anything.

    python3 -m breadquest net add --name "Sam Lee" --company "Example GmbH" --channel linkedin [--role ...] [--note ...]
    python3 -m breadquest net log ID coffee_chat [--date D] [--note N] [--app FOLDER]
    python3 -m breadquest net list [--stage referral]
    python3 -m breadquest net followups [--today D]
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

STAGES = ("request", "connected", "coffee_chat", "referral", "interview", "offer")
ENDS = ("ignored", "declined", "closed")
CHANNELS = ("linkedin", "email", "event", "alumni", "professor", "friend", "other")
IGNORE_DAYS = 14
# days without a move before a reminder: a thank-you after a chat, a nudge after connecting
FOLLOW = {"request": 10, "connected": 7, "coffee_chat": 3, "referral": 14}

SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    company TEXT NOT NULL,
    role TEXT,
    channel TEXT,
    stage TEXT NOT NULL,
    furthest TEXT NOT NULL,           -- furthest stage reached, kept when the contact ends
    application TEXT,                 -- application folder this contact referred or helped with
    created TEXT NOT NULL,
    updated TEXT NOT NULL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS contact_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER NOT NULL REFERENCES contacts(id),
    date TEXT NOT NULL,
    stage TEXT NOT NULL,
    note TEXT
);
"""


def ensure(con) -> None:
    con.executescript(SCHEMA)


def _today(d: str | None) -> str:
    return d or dt.date.today().isoformat()


def add(con, name: str, company: str, channel: str = "linkedin", role: str = "", note: str = "",
        date: str | None = None, stage: str = "request") -> int:
    ensure(con)
    if stage not in STAGES:
        raise ValueError(f"stage must be one of {STAGES}")
    d = _today(date)
    cur = con.execute("INSERT INTO contacts (name, company, role, channel, stage, furthest, created, updated, note) "
                      "VALUES (?,?,?,?,?,?,?,?,?)", (name, company, role, channel, stage, stage, d, d, note))
    con.execute("INSERT INTO contact_events (contact_id, date, stage, note) VALUES (?,?,?,?)",
                (cur.lastrowid, d, stage, note or "added"))
    con.commit()
    return cur.lastrowid


def log(con, cid: int, stage: str, date: str | None = None, note: str = "", application: str | None = None) -> dict:
    ensure(con)
    if stage not in STAGES + ENDS:
        raise ValueError(f"stage must be one of {STAGES + ENDS}")
    row = con.execute("SELECT * FROM contacts WHERE id = ?", (cid,)).fetchone()
    if not row:
        raise ValueError(f"no contact {cid}")
    furthest = row["furthest"]
    if stage in STAGES and STAGES.index(stage) > STAGES.index(furthest):
        furthest = stage
    d = _today(date)
    con.execute("UPDATE contacts SET stage = ?, furthest = ?, updated = ?, application = COALESCE(?, application) "
                "WHERE id = ?", (stage, furthest, d, application, cid))
    con.execute("INSERT INTO contact_events (contact_id, date, stage, note) VALUES (?,?,?,?)", (cid, d, stage, note))
    con.commit()
    return dict(con.execute("SELECT * FROM contacts WHERE id = ?", (cid,)).fetchone())


def all_contacts(con) -> list[dict]:
    ensure(con)
    return [dict(r) for r in con.execute("SELECT * FROM contacts ORDER BY updated DESC, id DESC")]


def expire(con, today: dt.date | None = None) -> list[int]:
    """Requests with no answer for IGNORE_DAYS → ignored."""
    ensure(con)
    cutoff = ((today or dt.date.today()) - dt.timedelta(days=IGNORE_DAYS)).isoformat()
    ids = [r["id"] for r in con.execute("SELECT id FROM contacts WHERE stage = 'request' AND updated <= ?", (cutoff,))]
    for i in ids:
        log(con, i, "ignored", (today or dt.date.today()).isoformat(), f"no answer in {IGNORE_DAYS} days")
    return ids


def followups(con, today: dt.date | None = None) -> list[dict]:
    today = today or dt.date.today()
    out = []
    for c in all_contacts(con):
        days = FOLLOW.get(c["stage"])
        if days is None:
            continue
        idle = (today - dt.date.fromisoformat(c["updated"])).days
        if idle >= days:
            what = {"request": "no answer yet: leave it or try another channel",
                    "connected": "connected but no conversation: send a short, specific question",
                    "coffee_chat": "send a thank-you with one thing you took from the chat",
                    "referral": "ask politely whether the referral went through"}[c["stage"]]
            out.append({**c, "idle": idle, "what": what})
    return out


def table(rows: list[dict]) -> str:
    lines = ["| ID | Name | Company | Channel | Stage | Furthest | Updated | Application |", "|---:|---|---|---|---|---|---|---|"]
    lines += [f"| {r['id']} | {r['name']} | {r['company']} | {r['channel'] or ''} | {r['stage']} | {r['furthest']} | "
              f"{r['updated']} | {r['application'] or ''} |" for r in rows]
    return "\n".join(lines)


def referred_folders(con) -> set[str]:
    ensure(con)
    return {r["application"].rstrip("/") for r in con.execute(
        "SELECT application FROM contacts WHERE application IS NOT NULL AND furthest IN ('referral','interview','offer')")}
