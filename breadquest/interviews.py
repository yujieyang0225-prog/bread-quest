"""After the application: replies, follow-ups, interviews and the shared story bank.

Ideas taken from career-ops (MIT; followup-cadence.mjs, modes/reply-watch.md, modes/interview/*,
story-provenance-check.mjs), rebuilt on this workspace's application folders and evidence IDs.

- `app log FOLDER EVENT` records what happened (a follow-up you sent, a reply, an interview invitation, ...) in the
  record's status history. Events that change the status (interview invitation, rejection, offer) go through
  apps.set_status, so the tracker, the registry and the Finder tag stay in step.
- `app followups` lists what is due: follow-ups on silent applications, the thank-you note after an interview,
  upcoming interviews without a prep file. It only reminds; nothing here sends anything.
- `stories check` checks interview-prep/story-bank.md: every story names evidence IDs that exist, and every number
  in a story appears in the evidence files, so a figure invented for one interview cannot become a "fact" later.
"""

import datetime as dt
import re
from pathlib import Path

from . import apps, ws

ROOT = apps.ROOT
STORY_BANK = ws.path("interview_prep") / "story-bank.md"
# Files whose text counts as evidence for a number in a story (the same sources CV claims must trace to).
EVIDENCE_FILES = ws.files("evidence") + [ws.path("master_cv")] + ws.files("extra_evidence")

# Cadence for German employers: HR teams usually take two to three weeks for working-student roles, so the
# common default of 7 days would chase too early. A reminder, not a rule: the user decides whether to write.
FIRST_FOLLOWUP_DAYS = 14
NEXT_FOLLOWUP_DAYS = 10
MAX_FOLLOWUPS = 2
THANK_YOU_DAYS = 1          # send the thank-you note within a day of the interview
AFTER_INTERVIEW_DAYS = 7    # no news this long after the interview: ask politely about the next step
PREP_LEAD_DAYS = 7          # an interview this close without Interview_Prep_<date>.md is flagged

# event -> status it sets (None = history only)
EVENTS = {
    "follow-up": None,         # the user sent a follow-up (email or LinkedIn)
    "reply": None,             # the employer answered without a decision (receipt confirmation, "still reviewing")
    "info-request": None,      # the employer asked for a document or an answer
    "interview-invite": "interview",
    "interview-held": None,
    "thank-you": None,         # the user sent a thank-you note after an interview
    "rejection": "rejected",
    "offer": "offer",
}
EVENT_PREFIX = "event: "
ACTIVE = ("applied", "interview")


def history(body: str) -> list[dict]:
    """Rows of the '## Status history' table: [{'date', 'status', 'note'}], oldest first."""
    if "## Status history" not in body:
        return []
    rows = []
    for line in body.split("## Status history", 1)[1].splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 3 and re.match(r"\d{4}-\d{2}-\d{2}$", cells[0]):
            rows.append({"date": cells[0], "status": cells[1], "note": " | ".join(cells[2:])})
    return rows


def log_event(con, folder: Path, event: str, note: str = "", when: str | None = None, at: str | None = None) -> str:
    """Record an event. Returns the application's status afterwards."""
    if event not in EVENTS:
        raise ValueError(f"event must be one of {sorted(EVENTS)}")
    when = when or apps.today()
    meta, body = apps.read_record(folder)
    status = EVENTS[event]
    text = f"[{event}] {note}".strip()
    if at:
        if not re.match(r"\d{4}-\d{2}-\d{2}( \d{2}:\d{2})?$", at):
            raise ValueError("--at must be YYYY-MM-DD or 'YYYY-MM-DD HH:MM'")
        text += f" (interview at {at})"
    if status and status != meta.get("status"):
        apps.set_status(con, folder, status, text, when)
        meta, body = apps.read_record(folder)
    else:
        body = apps.add_history(body, EVENT_PREFIX + event, text, when)
    if at:
        meta["interview_at"] = at
    apps.write_record(folder, meta, body)
    apps.write_tracker(folder.parents[1])
    return meta.get("status", "")


def _date(text: str | None) -> dt.date | None:
    try:
        return dt.date.fromisoformat((text or "")[:10])
    except ValueError:
        return None


def due(folder: Path, today: dt.date) -> dict | None:
    """What to do next for one sent application, or None when it is not active."""
    meta, body = apps.read_record(folder)
    status = meta.get("status")
    if status not in ACTIVE:
        return None
    rows = history(body)
    events = [(r["status"].removeprefix(EVENT_PREFIX), _date(r["date"]), r["note"]) for r in rows
              if r["status"].startswith(EVENT_PREFIX)]
    sent = _date(meta.get("submitted")) or next((_date(r["date"]) for r in rows if r["status"] == "applied"), None)
    item = {"folder": apps.rel(folder), "company": meta.get("company", ""), "position": meta.get("position", ""),
            "status": status, "submitted": sent.isoformat() if sent else "", "action": "", "when": "", "urgent": False}

    if status == "interview":
        at = _date(meta.get("interview_at"))
        held = [d for e, d, _ in events if e == "interview-held" and d]
        thanks = [d for e, d, _ in events if e == "thank-you" and d]
        heard = [d for e, d, _ in events if e in ("reply", "info-request") and d]
        if at and at >= today and not held:
            preps = list(folder.glob("Interview_Prep_*.md"))
            item["when"] = meta.get("interview_at", "")
            item["action"] = f"interview in {(at - today).days} day(s)" + ("" if preps else "; no Interview_Prep file yet")
            item["urgent"] = not preps and (at - today).days <= PREP_LEAD_DAYS
            return item
        last = max(held) if held else at
        if last is None:
            item["action"] = "interview status but no date: log it with `app log FOLDER interview-invite --at ...`"
            return item
        if not [d for d in thanks if d >= last]:
            item["when"] = (last + dt.timedelta(days=THANK_YOU_DAYS)).isoformat()
            item["action"] = "send a short thank-you note; then debrief (Interview_Debrief_<date>.md)"
            item["urgent"] = True
            return item
        after = [d for d in heard if d >= last]
        nxt = (max(after + [last]) + dt.timedelta(days=AFTER_INTERVIEW_DAYS))
        item["when"] = nxt.isoformat()
        item["action"] = "ask about the next step" if today >= nxt else "waiting for their decision"
        item["urgent"] = today >= nxt
        return item

    if sent is None:
        item["action"] = "applied, but no submission date recorded"
        return item
    followups = [d for e, d, _ in events if e == "follow-up" and d]
    contact = [d for e, d, _ in events if e in ("follow-up", "reply", "info-request") and d]
    last = max(contact + [sent])
    item["days_since_sent"] = (today - sent).days
    item["followups_sent"] = len(followups)
    if len(followups) >= MAX_FOLLOWUPS:
        nxt = last + dt.timedelta(days=NEXT_FOLLOWUP_DAYS)
        item["when"] = nxt.isoformat()
        item["action"] = ("no answer after two follow-ups: stop chasing, keep it as applied" if today >= nxt
                          else "waiting after the second follow-up")
        return item
    nxt = last + dt.timedelta(days=FIRST_FOLLOWUP_DAYS if not followups else NEXT_FOLLOWUP_DAYS)
    item["when"] = nxt.isoformat()
    if today >= nxt:
        item["action"] = "follow-up due" + (" (second)" if followups else "")
        item["urgent"] = True
    else:
        item["action"] = "waiting"
    return item


def followups(today: dt.date | None = None, root: Path = apps.APPS) -> list[dict]:
    today = today or dt.date.today()
    items = [i for f in apps.all_folders(root) if (i := due(f, today))]
    return sorted(items, key=lambda i: (not i["urgent"], i["when"] or "9999", i["company"]))


# ---------- story bank ----------

ID_RE = re.compile(r"\b([A-Z]{1,2}\d{1,3})\b")
NUMBER_RE = re.compile(r"(?<![\w.])(\d+(?:[.,]\d+)*)(?![\w])")


def known_ids(files=None) -> set[str]:
    ids = set()
    for f in files or ws.files("evidence"):
        if f.exists():
            ids |= set(ID_RE.findall(f.read_text(encoding="utf-8")))
    return ids


def _norm_number(n: str) -> str:
    return n.replace(",", "")


def parse_stories(text: str) -> list[dict]:
    stories = []
    for block in re.split(r"(?m)^### ", text)[1:]:
        title, _, rest = block.partition("\n")
        m = re.search(r"\*\*Evidence:\*\*(.*)", rest)
        stories.append({"title": title.strip(), "evidence": ID_RE.findall(m.group(1)) if m else [],
                        "has_evidence_line": bool(m), "body": rest})
    return stories


def check_stories(path: Path = STORY_BANK, evidence_files=None) -> list[tuple[bool, str]]:
    """PASS/FAIL lines: evidence IDs exist; every number in a story's S/T/A/R appears in an evidence file."""
    files = evidence_files or EVIDENCE_FILES
    if not path.exists():
        return [(False, f"{apps.rel(path)} not found")]
    ids = known_ids(files[:2])
    corpus = " ".join(_norm_number(n) for f in files if f.exists()
                      for n in NUMBER_RE.findall(f.read_text(encoding="utf-8")))
    known_numbers = set(corpus.split())
    results = []
    stories = parse_stories(path.read_text(encoding="utf-8"))
    if not stories:
        return [(False, "no stories (### headings) in the story bank")]
    for s in stories:
        if not s["has_evidence_line"] or not s["evidence"]:
            results.append((False, f"{s['title']}: no **Evidence:** line with IDs"))
            continue
        unknown = sorted(set(s["evidence"]) - ids)
        results.append((not unknown, f"{s['title']}: evidence {', '.join(s['evidence'])}"
                        + (f" — unknown IDs {', '.join(unknown)}" if unknown else "")))
        # Only the story itself (S/T/A/R lines), not the "Best for" or "Reflection" lines.
        star = "\n".join(l for l in s["body"].splitlines() if re.match(r"\s*[-*]?\s*\*\*[STAR] ", l))
        star = re.sub(r"\b[A-Z]{1,2}\d{1,3}\b", "", star)             # evidence IDs are not figures
        nums = {_norm_number(n) for n in NUMBER_RE.findall(star)}
        missing = sorted(n for n in nums if n not in known_numbers and len(n.replace(".", "")) > 1)
        results.append((not missing, f"{s['title']}: numbers " + ("all found in the evidence files" if not missing
                        else f"NOT in any evidence file: {', '.join(missing)}")))
    return results
