"""What gets interviews? Outcomes of sent applications by posting age, discovery source and fit.

Idea from claude-job-autopilot (MIT): there, postings applied to within about 3 days of going online earned most
interview invitations. This report checks whether that holds for your own applications, using the registry's
posting dates and first-seen sources and each application's status history. It is descriptive: with a few dozen
applications the rates are noisy, and the report says so.

    python3 -m breadquest outcomes [--out FILE]
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from . import apps, interviews

SENT = ("applied", "interview", "offer", "rejected", "withdrawn")
AGE_BUCKETS = ((3, "0–3 days"), (7, "4–7 days"), (14, "8–14 days"), (30, "15–30 days"), (10**6, "over 30 days"))
MIN_SAMPLE = 20


def _date(text) -> dt.date | None:
    try:
        return dt.date.fromisoformat(str(text)[:10])
    except (TypeError, ValueError):
        return None


def source_kind(src: str | None) -> str:
    s = (src or "").lower()
    if s.startswith("websearch:platform-"):
        return "job platform scan"
    if s.startswith("websearch"):
        return "web-search sweep"
    if s == "ba" or s.startswith("ba:") or "bundesagentur" in s:
        return "Bundesagentur feed"
    if not s or s.startswith(("manual", "chatgpt", "claude", "seed", "local")):
        return "manual / imported"
    return "employer feed"


def age_bucket(days: int | None) -> str:
    if days is None:
        return "posting date unknown"
    for limit, label in AGE_BUCKETS:
        if days <= limit:
            return label
    return AGE_BUCKETS[-1][1]


def fit_band(score) -> str:
    try:
        s = int(str(score).strip())
    except (TypeError, ValueError):
        return "no score"
    return "fit ≥ 70" if s >= 70 else ("fit 50–69" if s >= 50 else "fit < 50")


def outcome(meta: dict, body: str) -> str:
    """interview (any invitation, even if later rejected) | rejected | waiting | withdrawn."""
    hist = interviews.history(body)
    invited = meta.get("status") in ("interview", "offer") or any(
        h["status"] in ("interview", "offer", "event: interview-invite") or "interview-invite" in h["note"]
        for h in hist)
    if invited:
        return "interview"
    return {"rejected": "rejected", "withdrawn": "withdrawn"}.get(meta.get("status"), "waiting")


def collect(con, root=apps.APPS) -> list[dict]:
    rows = []
    for folder in apps.all_folders(root):
        meta, body = apps.read_record(folder)
        if meta.get("status") not in SENT:
            continue
        sent = _date(meta.get("submitted"))
        job = None
        if meta.get("registry_key"):
            job = con.execute("SELECT employer_posted_at, board_posted_at, first_seen_at, first_seen_src FROM jobs "
                              "WHERE key = ?", (meta["registry_key"],)).fetchone()
        posted = None
        if job:
            posted = _date(job["employer_posted_at"]) or _date(job["board_posted_at"])
        age = (sent - posted).days if sent and posted else None
        rows.append({"company": meta.get("company", ""), "position": meta.get("position", ""),
                     "sent": sent, "age": age, "age_bucket": age_bucket(age),
                     "source": source_kind(job["first_seen_src"] if job else None),
                     "fit": fit_band(meta.get("match_score")), "outcome": outcome(meta, body)})
    return rows


def _table(rows: list[dict], key: str, order: list[str] | None = None) -> list[str]:
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r)
    names = [n for n in (order or []) if n in groups] + sorted(n for n in groups if n not in (order or []))
    out = ["| Group | Sent | Interview | Rejected | Waiting | Interview rate |", "|---|---:|---:|---:|---:|---:|"]
    for n in names:
        g = groups[n]
        c = {k: sum(r["outcome"] == k for r in g) for k in ("interview", "rejected", "waiting")}
        out.append(f"| {n} | {len(g)} | {c['interview']} | {c['rejected']} | {c['waiting']} | "
                   f"{c['interview'] / len(g):.0%} |")
    return out


def report(con, root=apps.APPS, today: dt.date | None = None) -> str:
    today = today or dt.date.today()
    rows = collect(con, root)
    n = len(rows)
    lines = [f"# Application outcomes ({today.isoformat()})", "",
             f"{n} sent applications; interview = any invitation, even if a rejection followed. "
             "Posting age = days from the employer's (else the job board's) posting date to the day it was sent."]
    if n < MIN_SAMPLE:
        lines.append(f"**Small sample ({n} < {MIN_SAMPLE}): read the rates as hints, not evidence.**")
    for title, key, order in (("By posting age when sent", "age_bucket", [b for _, b in AGE_BUCKETS] + ["posting date unknown"]),
                              ("By how the role was found", "source", None),
                              ("By fit score", "fit", ["fit ≥ 70", "fit 50–69", "fit < 50", "no score"])):
        lines += ["", f"## {title}", ""] + _table(rows, key, order)
    unknown = sum(r["age"] is None for r in rows)
    if unknown:
        lines += ["", f"{unknown} application(s) have no posting date in the registry (legacy or manual imports)."]
    return "\n".join(lines) + "\n"
