"""The morning shortlist for "今天的岗位" / "show today's jobs" .

The daily run is on demand only: run it when the candidate asks for today's jobs; the agent
syncs mail, runs the search (feeds, sweep, platform scan, triage), then:

    python3 -m breadquest today list      numbered table of open roles worth applying to, best first
    python3 -m breadquest today pick 1,3  the registry keys of the picked rows (then `app new --key KEY`)

Only picked roles get application folders. A role shown but not picked within PICK_DAYS days is marked
user_action=passed so it stops coming back; `set KEY user_action=none`
brings one back.
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from . import apps, db, outcomes, ws

PICK_DAYS = 2
CATEGORIES = tuple(ws.SEARCH.get("categories", ("working_student", "internship", "research_assistant")))
OPEN = ("employer_live", "employer_page_only", "third_party_only", "unknown")
SCHEMA = """
CREATE TABLE IF NOT EXISTS shortlist_shown (
    key TEXT PRIMARY KEY,
    first_shown TEXT NOT NULL
);
"""


def ensure(con) -> None:
    con.executescript(SCHEMA)


def expire(con, day: dt.date) -> list[str]:
    """Roles shown PICK_DAYS or more days ago and still untouched → passed."""
    ensure(con)
    cutoff = (day - dt.timedelta(days=PICK_DAYS)).isoformat()
    keys = [r["key"] for r in con.execute(
        "SELECT s.key FROM shortlist_shown s JOIN jobs j ON j.key = s.key "
        "WHERE s.first_shown <= ? AND j.user_action = 'none'", (cutoff,))]
    for k in keys:
        db.upsert_job(con, k, user_action="passed")
    con.commit()
    return keys


FRESH_DAYS = 3     # roles first seen this recently come first: early applications get more interviews


def candidates(con, limit: int = 15, day: dt.date | None = None) -> list[dict]:
    fresh = ((day or dt.date.today()) - dt.timedelta(days=FRESH_DAYS)).isoformat()
    q = (f"SELECT * FROM jobs WHERE triage IN ('shortlist','candidate') AND user_action = 'none' "
         f"AND status IN ({','.join('?' * len(OPEN))}) AND COALESCE(area, '') != 'outside' "
         f"AND category IN ({','.join('?' * len(CATEGORIES))}) "
         f"ORDER BY first_seen_at >= ? DESC, COALESCE(fit_score, 0) DESC, first_seen_at DESC LIMIT ?")
    out = []
    for r in con.execute(q, (*OPEN, *CATEGORIES, fresh, limit)):
        posted = outcomes._date(r["employer_posted_at"]) or outcomes._date(r["board_posted_at"])
        out.append({"key": r["key"], "employer": r["employer"], "title": r["title"], "city": r["city"] or "",
                    "fit": r["fit_score"], "triage": r["triage"], "category": r["category"],
                    "hours": r["weekly_hours"] or "", "source": outcomes.source_kind(r["first_seen_src"]),
                    "first_seen": (r["first_seen_at"] or "")[:10], "posted": posted.isoformat() if posted else "",
                    "deadline": r["deadline"] or "", "url": r["official_url"] or r["apply_url"] or r["source_url"] or "",
                    "why": (r["fit_notes"] or "")[:160], "gaps": (r["gaps"] or "")[:120],
                    "docs": r["doc_lang"] or ""})
    return out


def shortlist(con, day: dt.date | None = None, limit: int = 15) -> tuple[list[dict], list[str], Path]:
    day = day or dt.date.today()
    passed = expire(con, day)
    rows = candidates(con, limit, day)
    for r in rows:
        con.execute("INSERT OR IGNORE INTO shortlist_shown VALUES (?, ?)", (r["key"], day.isoformat()))
    con.commit()
    out = ws.output("reports", day.isoformat(), "shortlist.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    return rows, passed, out


def table(rows: list[dict]) -> str:
    lines = ["| # | Fit | Company | Role | Where | Docs | Found via | Posted | First seen | Deadline |",
             "|---:|---:|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        lines.append(f"| {i} | {r['fit'] or ''} | {r['employer']} | [{r['title']}]({r['url']}) | {r['city']} | {r.get('docs', '')} | "
                     f"{r['source']} | {r['posted']} | {r['first_seen']} | {r['deadline']} |".replace("[](", "("))
    return "\n".join(lines)


def pick(path: Path, numbers: str) -> list[dict]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    picked = []
    for part in numbers.replace(" ", "").split(","):
        if "-" in part:
            a, b = map(int, part.split("-"))
            picked += range(a, b + 1)
        elif part:
            picked.append(int(part))
    bad = [n for n in picked if not 1 <= n <= len(rows)]
    if bad:
        raise ValueError(f"no row {bad} in {path} (1–{len(rows)})")
    return [rows[n - 1] for n in dict.fromkeys(picked)]
