#!/usr/bin/env python3
"""Generate output/cv/cv.html from the master resume (default: master.md).

The master resume stays the single source of truth: source IDs ([H1], [E01–E24] ...) and
review notes (> ...) are stripped, dates move into the left column as MM/YYYY, and the
interests below are added because the master file does not hold them. No photo.

Usage (from the Job folder):
    python3 tools/cv/build_cv.py [--master output/resume/master-original.md]
    python3 tools/cv/build_cv.py --one-page --out output/cv/cv-1page.html
Then render both PDFs with: bash tools/cv/build_cv.sh

Per-job CV (used by the daily job packages): keep only the listed bullets, in that order, and
optionally replace the tagline/profile with job-specific wording drawn from the same evidence:
    python3 tools/cv/build_cv.py --one-page --keep H2,H4,R5,H8,M1,T1 \
        --tagline "..." --profile "..." --out DIR/cv.html --pdf DIR/CV_Name_Employer.pdf

--one-page keeps only the bullets whose source IDs are in ONE_PAGE_KEEP, drops Interests
and sets 10 pt body text with tight spacing so everything fits on one A4 page. Each bullet
should run to at most two lines and open with its own verb; bullet_lines() and repeated_openers()
check this and the build warns otherwise.
Bold one key result per bullet with **...** in the master or the tailored source.
"""

import argparse
import html
import os
import re
import subprocess
import tempfile
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from breadquest import ws  # noqa: E402

ROOT = str(ws.HOME)
CHROME = os.environ.get("CHROME") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CV = ws.PROFILE.get("cv", {})
INTERESTS = CV.get("interests", "")          # one line, printed on the long CV only
# Strongest bullet per theme (10 pt, two lines each): verification, debugging, AI tooling, testing,
# sensor integration, prototyping, vehicle firmware.
# Sections printed before all others, in this order; the rest keep the master resume's order.
FIRST_SECTIONS = CV.get("first_sections", ["Profile", "Education"])
ONE_PAGE_KEEP = set(CV.get("one_page_keep", []))   # bullet IDs on the general one-page CV; empty = all
# Skills rows on the general one-page CV (per-job CVs carry their own Skills section; the 2-page CV shows all rows).
ONE_PAGE_SKILLS = CV.get("one_page_skills") or None
# Bullets kept out of the general CVs; they appear only in variants (output/cv/variants/*.json).
GENERAL_EXCLUDE = set(CV.get("general_exclude", []))

MONTHS = {m: i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], start=1)}
MONTH = r"(January|February|March|April|May|June|July|August|September|October|November|December)"
RANGE_RE = re.compile(MONTH + r"(?: (\d{4}))?\s*[–-]\s*(?:" + MONTH + r" (\d{4})|(present))")
SINGLE_RE = re.compile(MONTH + r" (\d{4})")

CSS = """
  @page { size: A4; margin: 13mm 14mm 12mm 14mm; }
  :root { --ink: #1c1f24; --muted: #5d6470; --accent: #1f4f9c; }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; font-size: 9.4pt; line-height: 1.38; color: var(--ink); background: #fff; }
  header { margin-bottom: 4.5mm; }
  h1 { font-size: 23pt; font-weight: 400; color: var(--accent); margin: 0 0 1mm; letter-spacing: 0.2pt; }
  .tagline { font-size: 10.5pt; margin-bottom: 1.8mm; }
  .contact { font-size: 8.8pt; color: var(--muted); }
  .contact a { color: var(--muted); text-decoration: none; }
  section { margin-top: 3.6mm; }
  h2 { font-size: 10pt; font-weight: 600; color: var(--accent); text-transform: uppercase; letter-spacing: 0.6pt; margin: 0 0 1.8mm; padding-bottom: 0.8mm; border-bottom: 0.6pt solid var(--accent); break-after: avoid; }
  .entry { display: grid; grid-template-columns: 24mm 1fr; column-gap: 4mm; margin-bottom: 2.6mm; }
  .date { color: var(--muted); font-size: 8.5pt; padding-top: 0.5pt; white-space: nowrap; }
  .title { font-size: 10pt; font-weight: 600; break-after: avoid; }
  .title .org { font-weight: 400; }
  .sub { color: var(--accent); font-size: 8.8pt; margin: 0.3mm 0 0.8mm; break-after: avoid; }
  ul { margin: 0; padding-left: 3.6mm; }
  li { margin: 0 0 0.9mm; break-inside: avoid; }
  li::marker { color: var(--accent); }
  p { margin: 0; }
  .skills { display: grid; grid-template-columns: 34mm 1fr; column-gap: 4mm; row-gap: 1mm; margin: 0; }
  .skills dt { color: var(--muted); font-size: 8.8pt; }
  .skills dd { margin: 0; }
"""

ONE_PAGE_CSS = """
  @page { margin: 10mm 12mm 9mm 12mm; }
  body { font-size: 10pt; line-height: 1.27; }
  header { margin-bottom: 2.5mm; }
  h1 { font-size: 20pt; margin-bottom: 0.5mm; }
  .tagline { font-size: 10.5pt; margin-bottom: 1mm; }
  .contact { font-size: 9pt; }
  section { margin-top: 2.6mm; }
  h2 { font-size: 10.5pt; margin-bottom: 1.3mm; }
  .entry { margin-bottom: 1.8mm; }
  .title { font-size: 10.5pt; }
  .sub { font-size: 9.3pt; margin: 0.1mm 0 0.5mm; }
  li { margin-bottom: 0.5mm; }
  .skills { grid-template-columns: 27mm 1fr; row-gap: 0.5mm; }
  .skills dt { font-size: 9.3pt; }
"""
ONE_PAGE_WIDTH = "186mm"   # A4 width minus the one-page left and right margins
FULL_WIDTH = "182mm"
MAX_BULLET_LINES = 2

# Injected into a temporary copy of the CV: counts the rendered lines of every bullet at print width.
MEASURE_JS = """<script>
(function () {
  document.body.style.width = "%s";
  const out = [];
  for (const li of document.querySelectorAll("li")) {
    const range = document.createRange();
    range.selectNodeContents(li);
    const tops = [];
    for (const r of range.getClientRects()) {
      if (r.width >= 1 && !tops.some(t => Math.abs(t - r.top) < 4)) tops.push(r.top);
    }
    out.push(tops.length + "\\t" + li.textContent.replace(/\\s+/g, " ").trim());
  }
  const pre = document.createElement("pre");
  pre.id = "bullet-lines";
  pre.textContent = out.join("\\n");
  document.body.appendChild(pre);
})();
</script>"""


def clean(text):
    """Drop source IDs and trailing provenance notes, then escape for HTML."""
    text = re.sub(r"\s*\[[A-Z]\d[^\]]*\]", "", text)
    text = re.sub(r"\s+—\s+(self-reported|levels as stated)[^.]*\.?", "", text)
    return text.strip()


def inline(text):
    out = html.escape(clean(text), quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)
    return re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', out)


def mmyyyy(month, year):
    return f"{MONTHS[month]:02d}/{year}"


def split_date(meta):
    """Pull the first date or date range out of a meta line; return (date column, remaining text)."""
    m = RANGE_RE.search(meta)
    if m:
        m1, y1, m2, y2, present = m.groups()
        end = "present" if present else mmyyyy(m2, y2)
        start = mmyyyy(m1, y1 or y2)
        date = f"{start} – {end}"
    else:
        m = SINGLE_RE.search(meta)
        if not m:
            return "", meta
        date = mmyyyy(*m.groups())
    rest = (meta[:m.start()] + meta[m.end():]).strip()
    rest = re.sub(r"\s*·\s*·\s*", " · ", rest).strip(" ·")
    return date, rest


def parse(path):
    doc = {"name": "", "tagline": "", "contact": [], "sections": []}
    section = None
    entry = None
    with open(path, encoding="utf-8") as f:
        lines = [l.rstrip("\n") for l in f]
    for line in lines:
        s = line.strip()
        if not s or s.startswith(">"):
            continue
        if line.startswith("# "):
            doc["name"] = s[2:]
        elif line.startswith("## "):
            section = {"title": s[3:], "entries": [], "paras": []}
            doc["sections"].append(section)
            entry = None
        elif section is None:
            if s.startswith("**") and not doc["tagline"]:
                doc["tagline"] = s.strip("*")
            else:
                doc["contact"].append(s.rstrip())
        elif s.startswith("**") and s.rstrip().endswith("**") and section["title"] not in ("Skills",):
            entry = {"title": s.strip("*").strip(), "meta": [], "bullets": []}
            section["entries"].append(entry)
        elif s.startswith("- ") and entry is not None:
            entry["bullets"].append(s[2:])
        elif entry is not None and not entry["bullets"]:
            entry["meta"].append(s)
        else:
            section["paras"].append(s)
    return doc


def render_title(title):
    if " | " in title:
        main, rest = title.split(" | ", 1)
        # Employer entries ("Example Group | Working Student ...") read better role-first.
        if re.search(r"Student|Member|Engineer|Intern", rest):
            return f'{html.escape(rest)} <span class="org">· {html.escape(main)}</span>'
        return f'{html.escape(main)} <span class="org">· {html.escape(rest)}</span>'
    if " — " in title:
        org, degree = title.split(" — ", 1)
        return f'{html.escape(degree)} <span class="org">· {html.escape(org)}</span>'
    return html.escape(title)


def bullet_ids(text):
    return {i for group in re.findall(r"\[([^\]]+)\]", text) for i in re.findall(r"\b[A-Z]\d+\b", group)}


def render_entry(entry, keep=None, order=None):
    date, subs = "", []
    for meta in entry["meta"]:
        d, rest = split_date(clean(meta))
        date = date or d
        if rest:
            subs.append(rest)
    out = [f'<div class="entry"><div class="date">{date}</div><div>',
           f'<div class="title">{render_title(entry["title"])}</div>']
    if subs:
        out.append(f'<div class="sub">{" · ".join(inline(x) for x in subs)}</div>')
    bullets = [b for b in entry["bullets"] if keep is None or bullet_ids(b) & keep]
    if order:
        rank = {i: n for n, i in enumerate(order)}
        bullets.sort(key=lambda b: min((rank.get(i, len(rank)) for i in bullet_ids(b)), default=len(rank)))
    if bullets:
        out.append("<ul>" + "".join(f"<li>{inline(b)}</li>" for b in bullets) + "</ul>")
    out.append("</div></div>")
    return "\n".join(out)


def render_skills(paras, only=None):
    rows = []
    for p in paras:
        m = re.match(r"\*\*(.+?):\*\*\s*(.+)", clean(p))
        if m:
            label, value = m.groups()
            if only and label not in only:
                continue
            rows.append(f"<dt>{html.escape(label)}</dt><dd>{html.escape(value.rstrip('. '))}</dd>")
    return '<dl class="skills">' + "".join(rows) + "</dl>"


def build(master, out_path, one_page=False, keep_ids=None, tagline=None, profile=None):
    doc = parse(master)
    keep = set(keep_ids) if keep_ids else (ONE_PAGE_KEEP or None if one_page else None)
    if tagline:
        doc["tagline"] = tagline
    if profile:
        for sec in doc["sections"]:
            if sec["title"] == "Profile":
                sec["paras"] = [profile]
    first = [t for t in FIRST_SECTIONS if any(sec["title"] == t for sec in doc["sections"])]
    doc["sections"].sort(key=lambda sec: first.index(sec["title"]) if sec["title"] in first else len(first))
    contact_line = inline(doc["contact"][0]) if doc["contact"] else ""
    # Printed CVs show the URL itself, not a "LinkedIn" label.
    links = " ".join(inline(re.sub(r"\[[^\]]+\]\((https?://(?:www\.)?([^)]+?))/?\)", r"[\2](\1)", c))
                     for c in doc["contact"][1:])
    body = [f"""<header>
  <div>
    <h1>{html.escape(doc['name'])}</h1>
    <div class="tagline">{html.escape(doc['tagline'])}</div>
    <div class="contact">{contact_line}<br>{links}</div>
  </div>
</header>"""]
    for sec in doc["sections"]:
        parts = [f"<section>\n<h2>{html.escape(sec['title'])}</h2>"]
        if sec["title"] == "Skills":
            only = ONE_PAGE_SKILLS if (one_page and not keep_ids) else None   # general one-page CV only
            parts.append(render_skills(sec["paras"], only))
        else:
            entries = sec["entries"]
            if keep is not None and sec["title"] == "Selected Projects":
                # A project with none of its bullets selected is left out instead of showing an empty heading.
                entries = [e for e in entries if not e["bullets"] or any(bullet_ids(b) & keep for b in e["bullets"])]
            parts += [render_entry(e, keep, keep_ids) for e in entries]
            parts += [f"<p>{inline(p)}</p>" for p in sec["paras"]]
        parts.append("</section>")
        body.append("\n".join(parts))
    if INTERESTS and not one_page:
        body.append(f"<section>\n<h2>Interests</h2>\n<p>{html.escape(INTERESTS)}</p>\n</section>")
    page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>CV – {html.escape(doc['name'])}</title>
<!-- Generated by tools/cv/build_cv.py from {os.path.relpath(master, ROOT)}. Edit the master, not this file. -->
<style>{CSS}{ONE_PAGE_CSS if one_page else ""}</style>
</head>
<body>
{chr(10).join(body)}
</body>
</html>
"""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"Wrote {os.path.relpath(out_path, ROOT)} from {os.path.relpath(master, ROOT)}")


def bullet_lines(html_path, width=ONE_PAGE_WIDTH):
    """Return [(lines, text)] for every bullet as Chrome lays it out at the printed page width."""
    with open(html_path, encoding="utf-8") as f:
        page = f.read()
    page = page.replace("</body>", MEASURE_JS % width + "\n</body>")
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tmp:
        tmp.write(page)
    try:
        dom = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--dump-dom", "file://" + tmp.name],
                             capture_output=True, text=True, check=True).stdout
    finally:
        os.unlink(tmp.name)
    m = re.search(r'<pre id="bullet-lines">(.*?)</pre>', dom, re.S)
    if not m:
        raise RuntimeError("could not measure bullet lines (Chrome returned no result)")
    rows = [line.split("\t", 1) for line in html.unescape(m.group(1)).splitlines() if "\t" in line]
    return [(int(n), text) for n, text in rows]


def long_bullets(html_path, width=ONE_PAGE_WIDTH, limit=MAX_BULLET_LINES):
    return [(n, text) for n, text in bullet_lines(html_path, width) if n > limit]


def repeated_openers(texts):
    """Opening verbs used by more than one bullet, e.g. {"built": 4}. Each bullet should open with its own verb."""
    counts = {}
    for t in texts:
        words = t.split()
        if words:
            w = words[0].strip(",.;:").lower()
            counts[w] = counts.get(w, 0) + 1
    return {w: n for w, n in counts.items() if n > 1}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--master", default=str(ws.path("master_cv")))
    p.add_argument("--out", default=str(ws.output("cv", "cv.html")))
    p.add_argument("--one-page", action="store_true", help="shortened single-page version")
    p.add_argument("--keep", help="comma-separated source IDs to keep, in display order (e.g. H2,H4,R5)")
    p.add_argument("--tagline", help="job-specific tagline under the name")
    p.add_argument("--profile", help="job-specific profile paragraph (same facts as the master profile)")
    p.add_argument("--pdf", help="also render this PDF with headless Chrome")
    a = p.parse_args()
    keep_ids = [i.strip() for i in a.keep.split(",") if i.strip()] if a.keep else None
    build(a.master, a.out, a.one_page, keep_ids, a.tagline, a.profile)
    if a.one_page:
        for n, text in long_bullets(a.out):
            print(f"WARNING: bullet runs to {n} lines (max {MAX_BULLET_LINES}): {text[:70]}…")
    if a.pdf:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={os.path.abspath(a.pdf)}", "file://" + os.path.abspath(a.out)],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"Wrote {os.path.relpath(a.pdf, ROOT)}")


if __name__ == "__main__":
    main()
