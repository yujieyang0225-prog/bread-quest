"""Evidence bank: one Markdown file per fact the candidate may claim (B1, onboarding).

Every CV bullet, letter sentence and interview story cites an evidence ID (E1, E2, ...). The bank is built with
the candidate in the agent's `onboard` mode (one question at a time, see AGENTS.md); this
module only stores, imports and checks it. Imported text (an old CV, a LinkedIn export) is raw material for the
interview: entries made from it start as `confirmed: no` and count only once the candidate has confirmed them.

    python3 -m breadquest evidence new --title "..." [--type work] [--org ...] [--role ...] [--dates ...] [--source ...]
    python3 -m breadquest evidence list
    python3 -m breadquest evidence check            # gaps per entry, IDs the master CV cites that do not exist
    python3 -m breadquest evidence confirm E3
    python3 -m breadquest evidence import FILE      # old CV (.pdf .docx .md .txt) or LinkedIn export (.zip / folder)
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
import subprocess
import zipfile
from pathlib import Path

from . import rules, ws

TYPES = ("work", "project", "education", "award", "volunteer", "certificate", "other")
SECTIONS = ("Situation", "Task", "Action", "Result", "Tools", "Numbers")
FIELD_RE = re.compile(r"^- (\w+):\s*(.*)$", re.M)
HEAD_RE = re.compile(r"^# (E\d+) · (.+)$", re.M)
CITE_RE = re.compile(r"\[([^\]]*\b[A-Z]\d+\b[^\]]*)\]")


def folder() -> Path:
    """The first evidence path that is a folder (default: <workspace>/evidence)."""
    for p in ws.paths("evidence"):
        if p.suffix != ".md":
            return p
    return ws.HOME / "evidence"


def parse(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    m = HEAD_RE.search(text)
    if not m:
        return None
    fields = {k: v.strip() for k, v in FIELD_RE.findall(text.split("\n## ", 1)[0])}
    sections = {}
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        name, _, body = block.partition("\n")
        sections[name.strip()] = body.strip()
    return {"id": m.group(1), "title": m.group(2).strip(), "path": path, "fields": fields, "sections": sections,
            "text": text}


def load(d: Path | None = None) -> list[dict]:
    d = d or folder()
    out = [e for p in sorted(d.glob("E*.md")) if (e := parse(p))] if d.exists() else []
    return sorted(out, key=lambda e: int(e["id"][1:]))


def next_id(entries: list[dict]) -> str:
    return f"E{max((int(e['id'][1:]) for e in entries), default=0) + 1}"


def new(title: str, type_: str = "work", org: str = "", role: str = "", dates: str = "", source: str = "",
        confirmed: bool = False, sections: dict | None = None, d: Path | None = None) -> Path:
    d = d or folder()
    d.mkdir(parents=True, exist_ok=True)
    eid = next_id(load(d))
    path = d / f"{eid}-{rules.slug(title)[:40] or 'entry'}.md"
    lines = [f"# {eid} · {title}", f"- type: {type_}", f"- org: {org}", f"- role: {role}", f"- dates: {dates}",
             f"- source: {source or 'interview ' + dt.date.today().isoformat()}",
             f"- confirmed: {'yes' if confirmed else 'no'}", "- proof: ", ""]
    for s in SECTIONS:
        lines += [f"## {s}", (sections or {}).get(s, ""), ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def confirm(eid: str, d: Path | None = None) -> Path:
    e = next((e for e in load(d) if e["id"] == eid), None)
    if not e:
        raise SystemExit(f"no evidence {eid}")
    e["path"].write_text(re.sub(r"^- confirmed:.*$", "- confirmed: yes", e["text"], count=1, flags=re.M),
                         encoding="utf-8")
    return e["path"]


def cited_ids(text: str) -> set[str]:
    return {i for group in CITE_RE.findall(text) for i in re.findall(r"\b[A-Z]\d+\b", group)}


def gaps(e: dict) -> list[str]:
    f, s = e["fields"], e["sections"]
    out = []
    if f.get("confirmed", "no").lower() != "yes":
        out.append("not confirmed by you yet")
    if not f.get("dates"):
        out.append("no dates")
    if e["fields"].get("type") in ("work", "project", "volunteer") and not s.get("Action"):
        out.append("no Action: what did you do yourself?")
    if e["fields"].get("type") in ("work", "project", "volunteer") and not s.get("Result"):
        out.append("no Result: what changed because of it?")
    if s.get("Result") and not re.search(r"\d", s.get("Result", "") + s.get("Numbers", "")):
        out.append("no number: is there a count, size, time or share you can back up?")
    return out


def check(master: Path | None = None, d: Path | None = None) -> list[tuple[bool, str]]:
    entries = load(d)
    ids = {e["id"] for e in entries}
    results = [(not gaps(e), f"{e['id']} {e['title']}" + (": " + "; ".join(gaps(e)) if gaps(e) else ""))
               for e in entries]
    master = master or ws.path("master_cv")
    if master.exists():
        cited = cited_ids(master.read_text(encoding="utf-8"))
        e_cited = {i for i in cited if i.startswith("E")}
        unknown = sorted(e_cited - ids, key=lambda i: int(i[1:]))
        results.append((not unknown, "master CV cites only existing evidence" +
                        (f" (unknown: {', '.join(unknown)})" if unknown else "")))
        unconfirmed = sorted(i for i in e_cited & ids if
                             next(e for e in entries if e["id"] == i)["fields"].get("confirmed") != "yes")
        results.append((not unconfirmed, "master CV cites only confirmed evidence" +
                        (f" (unconfirmed: {', '.join(unconfirmed)})" if unconfirmed else "")))
        unused = [e["id"] for e in entries if e["id"] not in cited and e["fields"].get("confirmed") == "yes"]
        if unused:
            results.append((True, f"confirmed but not in the master CV (fine; candidates for tailoring): "
                                  f"{', '.join(unused)}"))
    return results


def table(entries: list[dict]) -> str:
    lines = ["| ID | Title | Type | Dates | Confirmed | Open questions |", "|---|---|---|---|---|---|"]
    for e in entries:
        f = e["fields"]
        lines.append(f"| {e['id']} | {e['title']} | {f.get('type', '')} | {f.get('dates', '')} | "
                     f"{f.get('confirmed', 'no')} | {len(gaps(e))} |")
    return "\n".join(lines)


# ---------- imports: raw material for the onboarding interview ----------

def text_of(path: Path) -> str:
    """Plain text of an old CV: PDF (pdftotext), DOCX (document.xml), Markdown or text."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(path), "-"],
                              capture_output=True, text=True, check=True).stdout
    if suffix == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    return path.read_text(encoding="utf-8", errors="replace")


LINKEDIN = {"Positions.csv": ("work", "Company Name", "Title", "Description", "Started On", "Finished On"),
            "Education.csv": ("education", "School Name", "Degree Name", "Notes", "Start Date", "End Date"),
            "Projects.csv": ("project", "Title", "Title", "Description", "Started On", "Finished On"),
            "Volunteering.csv": ("volunteer", "Company Name", "Role", "Description", "Started On", "Finished On"),
            "Honors.csv": ("award", "Issuer", "Title", "Description", "Issued On", "Issued On")}


def _linkedin_rows(path: Path) -> list[tuple[str, list[dict]]]:
    out = []
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                base = Path(name).name
                if base in LINKEDIN:
                    out.append((base, list(csv.DictReader(io.StringIO(z.read(name).decode("utf-8-sig"))))))
    elif path.is_dir():
        for base in LINKEDIN:
            if (path / base).exists():
                out.append((base, list(csv.DictReader((path / base).open(encoding="utf-8-sig")))))
    return out


def import_file(path: Path, d: Path | None = None) -> tuple[Path, list[Path]]:
    """Write the raw text to output/onboard/<date>/ and, for a LinkedIn export, one unconfirmed draft entry per row.
    Returns (raw text file, draft entries)."""
    out_dir = ws.output("onboard", dt.date.today().isoformat())
    out_dir.mkdir(parents=True, exist_ok=True)
    drafts = []
    rows = _linkedin_rows(path)
    if rows:
        parts = []
        for base, items in rows:
            type_, org_k, role_k, desc_k, start_k, end_k = LINKEDIN[base]
            for r in items:
                org, role = r.get(org_k, "").strip(), r.get(role_k, "").strip()
                dates = f"{r.get(start_k, '').strip()} – {r.get(end_k, '').strip() or 'present'}"
                desc = r.get(desc_k, "").strip()
                parts.append(f"## {type_}: {role} · {org} ({dates})\n{desc}\n")
                drafts.append(new(f"{role} · {org}" if role != org else org, type_, org, role, dates,
                                  f"LinkedIn export {path.name}", sections={"Action": desc}, d=d))
        raw = "\n".join(parts)
    else:
        raw = text_of(path)
    dest = out_dir / f"import-{rules.slug(path.stem)}.md"
    dest.write_text(f"# Imported from {path.name} ({dt.date.today()})\n\nRaw material for the onboarding interview; "
                    f"nothing here is evidence until you confirm it.\n\n{raw}", encoding="utf-8")
    return dest, drafts
