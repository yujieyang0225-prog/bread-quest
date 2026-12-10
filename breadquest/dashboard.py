"""Local dashboard: one self-contained HTML file (idea from claude-job-autopilot's job-dashboard, MIT).

    python3 -m breadquest app dashboard [--open]   → output/dashboard/Job-Dashboard.html

The design lives in breadquest/templates/dashboard.html (no data in it); a rebuild only swaps the data. The page reads
nothing from the internet and holds personal data, so it stays local: never publish it or send it anywhere.
Rebuilt after every mail sync, every status change through `app`, and at the end of "今天的岗位".
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
from pathlib import Path

from . import apps, interviews, mail, net, outcomes, ws

TEMPLATE = ws.TEMPLATES / "dashboard.html"
OUT = ws.output("dashboard", "Job-Dashboard.html")
FILES = (apps.UPLOAD_CV, apps.UPLOAD_LETTER, "Job_Description.md", "Hiring_Manager_Review.md", "CV_Change_Log.md")
JD_CHARS = 6000


def _link(path: Path, out_dir: Path) -> str:
    """Relative link from the dashboard file, so the page also works opened by double-click."""
    import os
    return os.path.relpath(path, out_dir).replace(os.sep, "/")


def _job(con, key: str | None):
    if not key:
        return None
    return con.execute("SELECT employer_posted_at, board_posted_at, first_seen_at, first_seen_src FROM jobs "
                       "WHERE key = ?", (key,)).fetchone()


def rows(con, root: Path = apps.APPS, out_dir: Path = OUT.parent) -> list[dict]:
    mail.ensure(con)
    out = []
    for folder in apps.all_folders(root):
        meta, body = apps.read_record(folder)
        job = _job(con, meta.get("registry_key"))
        sent = outcomes._date(meta.get("submitted"))
        posted = (outcomes._date(job["employer_posted_at"]) or outcomes._date(job["board_posted_at"])) if job else None
        age = (sent - posted).days if sent and posted else None
        hist = interviews.history(body)
        mails = mail.mails_for(con, folder)
        confirmed = any(m["cls"] in ("confirmation", "application_sent") for m in mails) or any(
            "[reply]" in h["note"] or h["status"].endswith("reply") for h in hist)
        jd = folder / "Job_Description.md"
        out.append({
            "company": meta.get("company", ""), "position": meta.get("position", ""),
            "status": meta.get("status", ""), "score": meta.get("match_score", ""),
            "submitted": meta.get("submitted", ""), "created": meta.get("created", ""),
            "interview_at": meta.get("interview_at", ""), "link": meta.get("application_link", ""),
            "folder": apps.rel(folder), "source": outcomes.source_kind(job["first_seen_src"] if job else None),
            "posted": posted.isoformat() if posted else "", "age": age, "age_bucket": outcomes.age_bucket(age),
            "outcome": outcomes.outcome(meta, body) if meta.get("status") in outcomes.SENT else "",
            "confirmed": confirmed,
            "history": hist, "mails": mails,
            "files": [{"name": n, "href": _link(folder / n, out_dir)} for n in FILES if (folder / n).exists()]
                     + [{"name": f"submitted/{p.name}/", "href": _link(p, out_dir)}
                        for p in sorted((folder / "submitted").glob("*")) if p.is_dir()],
            "jd": jd.read_text(encoding="utf-8")[:JD_CHARS] if jd.exists() else "",
        })
    return out


def localize(html: str, lang: str) -> str:
    """The template is written in Chinese; any other language uses templates/dashboard.<lang>.json (default en)."""
    if lang.startswith("zh"):
        return html
    f = TEMPLATE.with_name(f"dashboard.{lang}.json")
    pairs = json.loads((f if f.exists() else TEMPLATE.with_name("dashboard.en.json")).read_text(encoding="utf-8"))
    for zh in sorted((k for k in pairs if not k.startswith("_")), key=len, reverse=True):
        html = html.replace(zh, pairs[zh])
    return html


def build(con, out: Path = OUT, root: Path = apps.APPS, open_it: bool = False, lang: str | None = None) -> Path:
    data = {"generated": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "rows": rows(con, root, out.parent),
            "contacts": [{k: c[k] for k in ("name", "company", "channel", "stage", "furthest", "application")}
                         for c in net.all_contacts(con)]}
    referred = net.referred_folders(con)
    for r in data["rows"]:
        r["referred"] = r["folder"].rstrip("/") in referred
    html = localize(TEMPLATE.read_text(encoding="utf-8"), lang or ws.PROFILE.get("ui", {}).get("language", "en"))
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    if "/*DATA*/null" not in html:
        raise ValueError("template has no /*DATA*/null placeholder")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html.replace("/*DATA*/null", payload, 1), encoding="utf-8")
    if open_it:
        subprocess.run(["open", str(out)], check=False)
    return out
