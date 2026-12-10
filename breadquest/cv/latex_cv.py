#!/usr/bin/env python3
"""LaTeX CV and cover letter ("classic" style), compiled with Tectonic.

Same content rules as build_cv.py, which still parses the master resume: source IDs are stripped, dates become
MM/YYYY, --one-page keeps only the selected bullets. Only the rendering changed (HTML + Chrome -> LaTeX).

General CVs (from the repo folder):
    python3 -m breadquest.cv.latex_cv                              # long CV    -> output/cv/CV_<name>.pdf
    python3 -m breadquest.cv.latex_cv --one-page                   # 1-page CV  -> output/cv/CV_<name>_1page.pdf
Per-job CV (normally via `python3 -m breadquest app build FOLDER`):
    python3 -m breadquest.cv.latex_cv --one-page --master FOLDER/CV_Tailored_Source.md --keep H2,H4 \
        --tagline "..." --profile "..." --tex FOLDER/CV_Tailored.tex --pdf "FOLDER/CV_<name>.pdf"

Every bullet is written as \\cvbullet{...} on its own line; the build logs how many lines LaTeX set it on
(BULLETLINES:n:), which is how the "at most two lines" rule is checked without Chrome.
"""
import argparse
import datetime as dt
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from breadquest import ws  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = str(ws.HOME)
_spec = importlib.util.spec_from_file_location("build_cv", os.path.join(HERE, "build_cv.py"))
bc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bc)

MAX_BULLET_LINES = bc.MAX_BULLET_LINES
repeated_openers = bc.repeated_openers
TECTONIC = shutil.which("tectonic") or "/opt/homebrew/bin/tectonic"

SYMBOLS = {"≤": r"\ensuremath{\le}", "≥": r"\ensuremath{\ge}", "≈": r"\ensuremath{\approx}", "×": r"\ensuremath{\times}",
           "→": r"\ensuremath{\rightarrow}", "±": r"\ensuremath{\pm}", "µ": r"\ensuremath{\mu}", "μ": r"\ensuremath{\mu}"}


def esc(s):
    rep = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
           "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", **SYMBOLS}
    return "".join(rep.get(c, c) for c in s)


def tex_inline(text, strip_ids=True):
    """Markdown-ish line -> LaTeX: escapes, **bold**, [label](url)."""
    if strip_ids:
        text = bc.clean(text)
    links = []

    def hold(m):
        links.append((m.group(1), m.group(2)))
        return f"\x00{len(links) - 1}\x00"
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", hold, text)
    out = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", esc(text))
    return re.sub("\x00(\\d+)\x00", lambda m: r"\href{%s}{%s}" % (
        links[int(m.group(1))][1].replace("%", r"\%").replace("#", r"\#"), esc(links[int(m.group(1))][0])), out)


def title_parts(title):
    """(bold line, italic organisation) in the same reading order as build_cv.render_title."""
    if " | " in title:
        main, rest = title.split(" | ", 1)
        if re.search(r"Student|Member|Engineer|Intern", rest):
            return rest, main
        return main, rest
    if " — " in title:
        org, degree = title.split(" — ", 1)
        return degree, org
    return title, ""


PREAMBLE = r"""\documentclass[10pt]{article}
\usepackage[a4paper,top=10mm,bottom=9mm,left=13mm,right=13mm]{geometry}
\usepackage{fontspec}
\setmainfont{lmroman10}[Extension=.otf,UprightFont=*-regular,BoldFont=*-bold,ItalicFont=*-italic,BoldItalicFont=*-bolditalic,SmallCapsFont=lmromancaps10-regular,Ligatures={TeX,NoCommon},SmallCapsFeatures={Ligatures={TeX,NoCommon}}]  %% ATS: no ff/fi ligatures in the text layer
\usepackage{enumitem,tabularx,array,titlesec}
\usepackage[hidelinks,pdfauthor={%(name)s},pdftitle={CV %(name)s}]{hyperref}
\pagestyle{empty}
\setlength{\parindent}{0pt}
\frenchspacing
\titleformat{\section}{\large\scshape\raggedright}{}{0pt}{}[\vspace{-6pt}\rule{\textwidth}{0.5pt}]
\titlespacing*{\section}{0pt}{%(secbefore)s}{4pt}
\makeatletter
\newcommand{\cvbullet}[1]{\item #1\par\edef\cv@n{\the\prevgraf}\typeout{BULLETLINES:\cv@n:}}
\makeatother
\newcommand{\cventry}[3]{\textbf{#1}\hfill{\small #2}\par\ifx&#3&\else{\small\itshape #3}\par\fi\vspace{1pt}}
\setlist[itemize]{leftmargin=12pt,itemsep=0pt,topsep=1pt,parsep=0pt,label=\small$\bullet$}
"""


def build_tex(master, tex_path, one_page=False, keep_ids=None, tagline=None, profile=None):
    """Write the CV as LaTeX. Same selection logic as build_cv.build. Returns the plain text of every bullet."""
    doc = bc.parse(master)
    keep = set(keep_ids) if keep_ids else (bc.ONE_PAGE_KEEP or None if one_page else None)
    if tagline:
        doc["tagline"] = tagline
    if profile:
        for sec in doc["sections"]:
            if sec["title"] == "Profile":
                sec["paras"] = [profile]
    if not keep_ids:
        # The general hardware/embedded CVs leave out bullets that live only in the AI/data variant
        # entries left without bullets are dropped.
        for sec in doc["sections"]:
            if sec.get("entries"):
                kept = []
                for e in sec["entries"]:
                    before = len(e["bullets"])
                    e["bullets"] = [b for b in e["bullets"] if not (bc.bullet_ids(b) & bc.GENERAL_EXCLUDE)]
                    if e["bullets"] or not before:
                        kept.append(e)
                sec["entries"] = kept
    if one_page and not keep_ids and not profile:
        # The general one-page CV has no Profile paragraph (v1.17); its tagline does that job.
        doc["sections"] = [sec for sec in doc["sections"] if sec["title"] != "Profile"]
    first = [t for t in bc.FIRST_SECTIONS if any(sec["title"] == t for sec in doc["sections"])]
    doc["sections"].sort(key=lambda sec: first.index(sec["title"]) if sec["title"] in first else len(first))

    contact = tex_inline(doc["contact"][0]) if doc["contact"] else ""
    links = [tex_inline(re.sub(r"\[[^\]]+\]\((https?://(?:www\.)?([^)]+?))/?\)", r"[\2](\1)", c))
             for c in doc["contact"][1:]]
    sep = r" \enspace|\enspace "
    out = [PREAMBLE % {"secbefore": "7pt" if one_page else "9pt", "name": esc(doc["name"])}, r"\begin{document}", r"\begin{center}",
           r"{\Huge\scshape %s}\\[3pt]" % esc(doc["name"]),
           r"{\small %s}\\[2pt]" % esc(doc["tagline"]),
           r"{\small %s}" % sep.join([contact] + links), r"\end{center}\vspace{-6pt}"]
    plain = []
    for sec in doc["sections"]:
        out.append(r"\section*{%s}" % esc(sec["title"]))
        if sec["title"] == "Skills":
            only = bc.ONE_PAGE_SKILLS if (one_page and not keep_ids) else None
            rows = []
            for p in sec["paras"]:
                m = re.match(r"\*\*(.+?):\*\*\s*(.+)", bc.clean(p))
                if m and (not only or m.group(1) in only):
                    rows.append(r"\textbf{%s} & %s \\" % (esc(m.group(1)), tex_inline(m.group(2).rstrip(". "), False)))
            out += [r"\begin{tabularx}{\textwidth}{@{}l >{\raggedright\arraybackslash}X@{}}"] + rows + [r"\end{tabularx}"]
            continue
        entries = sec["entries"]
        if keep is not None and sec["title"] == "Selected Projects":
            entries = [e for e in entries if not e["bullets"] or any(bc.bullet_ids(b) & keep for b in e["bullets"])]
        for e in entries:
            date, subs = "", []
            for meta in e["meta"]:
                d, rest = bc.split_date(bc.clean(meta))
                date = date or d
                if rest:
                    subs.append(rest)
            role, org = title_parts(e["title"])
            sub = " · ".join([esc(org)] * bool(org) + [tex_inline(x) for x in subs])
            out.append(r"\cventry{%s}{%s}{%s}" % (esc(role), esc(date).replace("–", "--"), sub))
            bullets = [b for b in e["bullets"] if keep is None or bc.bullet_ids(b) & keep]
            if keep_ids:
                rank = {i: n for n, i in enumerate(keep_ids)}
                bullets.sort(key=lambda b: min((rank.get(i, len(rank)) for i in bc.bullet_ids(b)), default=len(rank)))
            if bullets:
                out.append(r"\begin{itemize}")
                for b in bullets:
                    out.append(r"\cvbullet{%s}" % tex_inline(b))
                    plain.append(re.sub(r"\*\*(.+?)\*\*", r"\1", bc.clean(b)))
                out.append(r"\end{itemize}")
            out.append(r"\vspace{3pt}")
        for p in sec["paras"]:
            out.append(tex_inline(p) + r"\par")
    if bc.INTERESTS and not one_page:
        out += [r"\section*{Interests}", esc(bc.INTERESTS) + r"\par"]
    out.append(r"\end{document}")
    with open(tex_path, "w", encoding="utf-8") as f:
        f.write("% Generated by tools/cv/latex_cv.py. Edit the master or CV_Tailored_Source.md, not this file.\n")
        f.write("\n".join(out) + "\n")
    return plain


def bullet_texts(tex_path):
    """Plain text of every \\cvbullet in a generated .tex file (for the verb check)."""
    texts = []
    with open(tex_path, encoding="utf-8") as f:
        for line in f:
            if line.startswith(r"\cvbullet{"):
                t = line.strip()[len(r"\cvbullet{"):-1]
                t = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", t)
                t = re.sub(r"\\ensuremath\{\\(\w+)\}", lambda m: {"le": "≤", "ge": "≥", "approx": "≈"}.get(m.group(1), ""), t)
                t = re.sub(r"\\text\w+\{([^}]*)\}", r"\1", t)
                texts.append(re.sub(r"\\([&%$#_{}])", r"\1", t))
    return texts


def ats_problems(pdf):
    """ATS check on the text layer : what a parser reads must match the page.
    Flags glyphs the font lacks (extract as U+FFFD, e.g. Greek letters such as sigma), ff/fi ligatures, unmapped CID
    glyphs, images, fonts that are not embedded, and a missing e-mail address."""
    txt = subprocess.run(["pdftotext", "-enc", "UTF-8", pdf, "-"], capture_output=True, text=True).stdout
    out = []
    if "\ufffd" in txt or "(cid:" in txt:
        out.append("characters without a glyph in the font (write them out, e.g. 'SD' instead of the sigma sign)")
    if re.search("[\ufb00-\ufb06]", txt):
        out.append("ligature glyphs in the text layer (fontspec must use Ligatures=NoCommon)")
    if ws.EMAIL and ws.EMAIL not in txt.replace("\n", ""):
        out.append("e-mail address not extractable as text")
    fonts = subprocess.run(["pdffonts", pdf], capture_output=True, text=True).stdout.splitlines()[2:]
    if any(len(l.split()) >= 5 and l.split()[-5] == "no" for l in fonts):
        out.append("a font is not embedded")
    if subprocess.run(["pdfimages", "-list", pdf], capture_output=True, text=True).stdout.splitlines()[2:]:
        out.append("contains images (ATS cannot read text in images)")
    return out


def compile_tex(tex_path, pdf_path=None):
    """Compile in a temp dir. Returns (pages, [(lines, bullet text)]). Writes pdf_path when given."""
    tmp = tempfile.mkdtemp(prefix="latex_cv_")
    try:
        r = subprocess.run([TECTONIC, "--keep-logs", "--chatter", "minimal", "--outdir", tmp, tex_path],
                           capture_output=True, text=True)
        stem = os.path.splitext(os.path.basename(tex_path))[0]
        if r.returncode:
            raise RuntimeError(f"LaTeX build failed for {tex_path}:\n{r.stderr[-2500:]}")
        with open(os.path.join(tmp, stem + ".log"), encoding="utf-8", errors="replace") as f:
            counts = [int(n) for n in re.findall(r"BULLETLINES:(\d+):", f.read())]
        pdf_tmp = os.path.join(tmp, stem + ".pdf")
        info = subprocess.run(["pdfinfo", pdf_tmp], capture_output=True, text=True).stdout
        m = re.search(r"^Pages:\s+(\d+)", info, re.M)
        for problem in ats_problems(pdf_tmp):
            print(f"ATS WARNING ({os.path.basename(pdf_path or tex_path)}): {problem}")
        if pdf_path:
            shutil.copyfile(pdf_tmp, pdf_path)
        texts = bullet_texts(tex_path)
        return (int(m.group(1)) if m else 0), list(zip(counts, texts))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------- cover letter ----------

LETTER = r"""\documentclass[11pt]{article}
\usepackage[a4paper,top=20mm,bottom=20mm,left=22mm,right=22mm]{geometry}
\usepackage{fontspec}
\setmainfont{lmroman10}[Extension=.otf,UprightFont=*-regular,BoldFont=*-bold,ItalicFont=*-italic,BoldItalicFont=*-bolditalic,SmallCapsFont=lmromancaps10-regular,Ligatures={TeX,NoCommon},SmallCapsFeatures={Ligatures={TeX,NoCommon}}]  %% ATS: no ff/fi ligatures in the text layer
\usepackage{enumitem}
\usepackage[hidelinks,pdfauthor={%(name)s},pdftitle={Cover Letter %(name)s}]{hyperref}
\pagestyle{empty}
\setlength{\parindent}{0pt}\setlength{\parskip}{6pt}
\frenchspacing
\setlist[itemize]{leftmargin=14pt,itemsep=1pt,topsep=0pt,label=\small$\bullet$}
%(language)s
\begin{document}
\begin{center}
{\LARGE\scshape %(name)s}\\[3pt]
{\small %(contact)s}\\[1pt]
{\small %(links)s}
\end{center}
\vspace{-4pt}\rule{\textwidth}{0.5pt}
\vspace{8pt}

%(company)s\hfill %(date)s

\vspace{4pt}
{\raggedright\textbf{%(subject)s}\par}

\vspace{2pt}
%(body)s
\end{document}
"""


def build_letter_tex(text, company, position, job_id, tex_path, master=None, lang="EN"):
    """Cover letter in the same classic style as the CV. `text` = the letter between the --- lines."""
    doc = bc.parse(master or str(ws.path("master_cv")))
    show = [tex_inline(re.sub(r"\[[^\]]+\]\((https?://(?:www\.)?([^)]+?))/?\)", r"[\2](\1)", c)) for c in doc["contact"]]
    contact, links = (show[0] if show else ""), r" \enspace|\enspace ".join(show[1:])
    blocks = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l for l in block.splitlines() if l.strip()]
        if lines and all(l.lstrip().startswith("- ") for l in lines):
            blocks.append("\\begin{itemize}\n" + "\n".join(r"\item " + tex_inline(l.lstrip()[2:], False) for l in lines)
                          + "\n\\end{itemize}")
        else:
            blocks.append("\\\\\n".join(tex_inline(l, False) for l in lines))
    # Records often keep language: EN (the CV language) for a German letter, so the letter text decides too.
    german = str(lang).upper().startswith("DE") or bool(re.search(r"Sehr geehrte|Mit freundlichen Grüßen|Liebe[sr]? ", text))
    subject = esc(position) + (r" \textperiodcentered{} " + esc(job_id) if job_id else "")
    with open(tex_path, "w", encoding="utf-8") as f:
        f.write(LETTER % {"name": esc(doc["name"]), "contact": contact, "company": esc(company),
                          "date": dt.date.today().strftime("%d.%m.%Y"), "subject": subject, "links": links,
                          "language": r"\usepackage{polyglossia}\setmainlanguage[spelling=new]{german}"
                          if german else r"\usepackage{polyglossia}\setmainlanguage{english}",
                          "body": "\n\n".join(blocks)})


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--master", default=str(ws.path("master_cv")))
    p.add_argument("--one-page", action="store_true")
    p.add_argument("--keep", help="comma-separated source IDs to keep, in display order")
    p.add_argument("--tagline")
    p.add_argument("--profile")
    p.add_argument("--name", default=f"CV_{ws.FILE_NAME.replace(' ', '_')}", help="general CV file name (without .pdf)")
    p.add_argument("--tex", help="where to write the .tex (default: output/cv/<name>[_1page].tex)")
    p.add_argument("--pdf", help="where to write the PDF (default: output/cv/<name>[_1page].pdf)")
    a = p.parse_args()
    base = os.path.join(str(ws.output("cv")), a.name + ("_1page" if a.one_page else ""))
    tex, pdf = a.tex or base + ".tex", a.pdf or base + ".pdf"
    keep = [i.strip() for i in a.keep.split(",") if i.strip()] if a.keep else None
    build_tex(a.master, tex, a.one_page, keep, a.tagline, a.profile)
    pages, rows = compile_tex(tex, pdf)
    print(f"Wrote {os.path.relpath(pdf, ROOT)} ({pages} page{'s' * (pages != 1)})")
    if a.one_page:
        for n, t in rows:
            if n > MAX_BULLET_LINES:
                print(f"WARNING: bullet runs to {n} lines (max {MAX_BULLET_LINES}): {t[:70]}…")
        for verb, n in repeated_openers([t for _, t in rows]).items():
            print(f"WARNING: {n} bullets open with \"{verb}\"")


if __name__ == "__main__":
    main()
