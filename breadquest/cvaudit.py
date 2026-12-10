"""`cv audit FILE`: a health check for a CV that has not been touched in a while (B2).

Reads an old CV (.pdf .docx .md .txt) and writes a numbered fix list to output/cv-audit/<date>-<name>.md.
Nothing is changed automatically: the agent goes through the list with the candidate and every accepted fix is
recorded like any other CV change. Checks are deliberately plain heuristics; each finding says why it matters.

Areas: stale dates, tense, length, contact and links, ATS readability (PDF), vague phrases, bullets without
results, repeated opening verbs, old or low-value skills, optional personal details.
"""
from __future__ import annotations

import datetime as dt
import re
import subprocess
from pathlib import Path

from . import evidence, rules, ws

MONTHS = ("jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|januar|februar|märz|maerz|april|mai|juni|juli|august|"
          "september|oktober|november|dezember")
YEAR_RE = re.compile(r"(?<!\d)(19[89]\d|20[0-4]\d)(?!\d)")
PRESENT_RE = re.compile(r"\b(present|current|now|today|heute|aktuell|seit|since)\b", re.I)
BULLET_RE = re.compile(r"^\s*(?:[-•*▪●◦·]|\d+\.)\s+(.+)$", re.M)
VAGUE = {
    r"\bresponsible for\b": "says the duty, not what you did or achieved",
    r"\bduties included\b": "a job description, not a result",
    r"\bhelped (?:with|to)\b|\bassisted (?:with|in)\b": "hides your own part; say what you did",
    r"\bvarious\b|\bseveral tasks\b|\betc\.?\b": "vague; name the actual things",
    r"\bteam player\b|\bhard[- ]?working\b|\bmotivated\b|\bpassionate\b|\bdetail[- ]oriented\b|\bfast learner\b":
        "self-description every CV has; show it with a result instead",
    r"\bverantwortlich für\b|\bzuständig für\b|\bunterstützung bei\b": "Aufgabe statt Ergebnis",
}
LOW_VALUE_SKILLS = {
    r"\bMS Office\b|\bMicrosoft Office\b|\bWord\b|\bInternet\b|\bE-?Mail\b|\bWindows\b": "assumed for most roles; "
    "keep only if the job asks for it (e.g. advanced Excel)",
    r"\bPython 2\b|\bFlash\b|\bSilverlight\b|\bVisual Basic 6\b|\bAngularJS\b|\bjQuery\b|\bSVN\b|\bWindows XP\b":
        "dated; keep only if a target job asks for it, otherwise list the current tool you used",
}
PERSONAL = r"\b(date of birth|geburtsdatum|geboren am|marital status|familienstand|religion|konfession|nationality|" \
           r"staatsangehörigkeit)\b"
PAST_VERB = re.compile(r"^[A-Z][a-z]+ed\b")


def text_of(path: Path) -> str:
    return evidence.text_of(path)


def pdf_info(path: Path) -> dict:
    out = {"pages": None, "images": False, "ligatures": False, "unmapped": False}
    try:
        info = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True).stdout
        m = re.search(r"^Pages:\s+(\d+)", info, re.M)
        out["pages"] = int(m.group(1)) if m else None
        txt = subprocess.run(["pdftotext", "-enc", "UTF-8", str(path), "-"], capture_output=True, text=True).stdout
        out["ligatures"] = bool(re.search("[ﬀ-ﬆ]", txt))
        out["unmapped"] = "�" in txt or "(cid:" in txt
        out["images"] = bool(subprocess.run(["pdfimages", "-list", str(path)], capture_output=True,
                                            text=True).stdout.splitlines()[2:])
    except FileNotFoundError:
        out["error"] = "poppler tools (pdfinfo, pdftotext, pdfimages) not installed"
    return out


def audit(path: Path, today: dt.date | None = None) -> list[dict]:
    """[{area, finding, why, fix}] in the order a reviewer would go through them."""
    today = today or dt.date.today()
    text = text_of(path)
    out = []

    def add(area, finding, why, fix):
        out.append({"area": area, "finding": finding, "why": why, "fix": fix})

    years = [int(y) for y in YEAR_RE.findall(text)]
    if years:
        last = max(years)
        if last < today.year - 1 and not PRESENT_RE.search(text):
            add("dates", f"the newest year on the CV is {last}",
                "a reader assumes nothing happened since", "add what you did since then (study, work, projects, "
                "courses) and end current roles with 'present'")
        elif last < today.year and not PRESENT_RE.search(text):
            add("dates", f"no current entry (newest year {last})", "the CV looks unfinished",
                "mark what you are doing now with 'present'")
    else:
        add("dates", "no years found", "a reader cannot place your experience", "add month and year to every entry")

    bullets = [b.strip() for b in BULLET_RE.findall(text)]
    if not bullets:
        add("structure", "no bullet points found", "dense paragraphs are skipped in a 30-second screen",
            "one bullet per result, each starting with a verb")
    with_number = [b for b in bullets if re.search(r"\d", b)]
    if bullets and len(with_number) < len(bullets) / 3:
        add("results", f"{len(with_number)} of {len(bullets)} bullets have a number",
            "results with a size, count, time or share are what screeners look for",
            "for each bullet ask: how many, how much, how fast, compared with what? Use only figures you can back up")
    openers = {}
    for b in bullets:
        w = b.split()[0].lower() if b.split() else ""
        openers.setdefault(w, []).append(b)
    rep = [w for w, bs in openers.items() if len(bs) >= 3 and len(w) > 2]
    if rep:
        add("wording", f"bullets start with the same verb: {', '.join(rep)}", "reads like a template",
            "use a precise, different verb for each bullet")
    long = [b for b in bullets if len(b) > 220]
    if long:
        add("wording", f"{len(long)} bullets longer than about two lines", "long bullets are not read",
            "one result per bullet, at most two lines")
    for pat, why in VAGUE.items():
        hits = sorted({m.group(0) for m in re.finditer(pat, text, re.I)})
        if hits:
            add("wording", f"vague phrase: {', '.join(hits)}", why, "replace with what you did and what came of it")
    for pat, why in LOW_VALUE_SKILLS.items():
        hits = sorted({m.group(0) for m in re.finditer(pat, text)})
        if hits:
            add("skills", f"{', '.join(hits)}", why, "check against 3 to 5 current job ads in your target field")
    present_blocks = [blk for blk in re.split(r"\n\s*\n", text) if PRESENT_RE.search(blk)]
    past_in_current = [b for blk in present_blocks for b in BULLET_RE.findall(blk) if PAST_VERB.match(b.strip())]
    if past_in_current:
        add("tense", f"{len(past_in_current)} bullets of a current role are in the past tense",
            "mixed tense looks careless", "current role: present tense; past roles: past tense")

    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        add("contact", "no e-mail address found as text", "recruiters and ATS cannot reach you",
            "put the e-mail address in the header as plain text")
    if not re.search(r"linkedin\.com|github\.com|gitlab\.com|portfolio|https?://", text, re.I):
        add("contact", "no LinkedIn, GitHub or portfolio link", "for technical roles a link to real work helps",
            "add the links that show your work (only ones that are up to date)")
    if re.search(PERSONAL, text, re.I):
        add("personal", "personal details (birth date, marital status, religion or nationality)",
            "not required and not used for screening in most countries", "remove them unless the employer asks; "
            "a work permit line is the exception if you need one")

    if path.suffix.lower() == ".pdf":
        info = pdf_info(path)
        if info.get("error"):
            add("ATS", info["error"], "the PDF checks were skipped", "install poppler and run again")
        if info.get("pages") and info["pages"] > 2:
            add("length", f"{info['pages']} pages", "an early-career CV is screened in under a minute",
                "one page for students and graduates, two at most")
        if info.get("unmapped"):
            add("ATS", "some characters cannot be read as text", "an ATS sees gaps or garbage",
                "use a standard font and write symbols out")
        if info.get("ligatures"):
            add("ATS", "ff/fi ligatures in the text layer", "keyword search may miss words like 'office'",
                "turn ligatures off or use another font")
        if info.get("images"):
            add("ATS", "the PDF contains images", "text inside images is invisible to an ATS; a photo is optional",
                "keep text as text; decide on the photo per country norm")
        if not text.strip():
            add("ATS", "no text layer at all (scanned or exported as an image)", "an ATS reads nothing",
                "export the CV again from the editor as text")
    return out


def report(path: Path, findings: list[dict], today: dt.date | None = None) -> Path:
    today = today or dt.date.today()
    dest = ws.output("cv-audit", f"{today.isoformat()}-{rules.slug(path.stem)}.md")
    dest.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# CV audit · {path.name} · {today}", "",
             f"{len(findings)} findings. Go through them one by one; accept, change or reject each. Nothing was "
             "changed in the CV. Every new or rewritten bullet must cite an evidence ID.", "",
             "| # | Area | Finding | Why it matters | Suggested fix | Decision |", "|---:|---|---|---|---|---|"]
    for i, f in enumerate(findings, 1):
        lines.append(f"| {i} | {f['area']} | {f['finding']} | {f['why']} | {f['fix']} | |")
    dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dest
