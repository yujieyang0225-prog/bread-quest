"""The long CV (two pages or more, every entry): for academic applications, open applications and LinkedIn.

    python3 -m breadquest cv long [--source resume/master-long.md] [--pdf output/cv/CV_<name>_long.pdf]

Source: a markdown CV body (default resume/master-long.md, else the master CV). `## Section`, `### Org | Role`
followed by a meta line "Place · Dates", bullets, and `**Label:** values` rows under Skills. Anything after a
`## Appendix` heading is left out. Converted to LaTeX in the same classic style as the one-page CVs and built with
Tectonic.
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from breadquest import ws  # noqa: E402

PREAMBLE = Path(__file__).with_name("long_preamble.tex")
EXPERIENCE_SECTIONS = {"Engineering Experience", "Experience", "Work Experience", "Professional Experience",
                       "Berufserfahrung", "Praktische Erfahrung"}
EDUCATION_SECTIONS = {"Education", "Ausbildung", "Studium"}
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December", "Januar", "Februar", "März", "Mai", "Juni", "Juli", "Oktober", "Dezember"]


def to_tex(src: Path, out: Path, preamble: Path = PREAMBLE) -> Path:
    text = src.read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"\s*\[[A-Z]{1,2}\d{1,3}(?:,\s*[A-Z]{1,2}\d{1,3})*\]", "", text)   # evidence IDs stay in the source
    head, sep, body = text.partition("\n## ")                    # master format **Org | Role** → ### entry,
    text = head + sep + re.sub(r"^\*\*([^*\n]+\|[^*\n]+)\*\*\s*$", r"### \1", body, flags=re.M)   # not the tagline
    text = text.split("## Appendix")[0]

    def esc(s):
        links = []
        def keep(m):
            links.append((m.group(1), m.group(2)))
            return f"\x00{len(links)-1}\x00"
        s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", keep, s)
        s = s.replace("\\", r"\textbackslash{}")
        for a, b in [("&", r"\&"), ("%", r"\%"), ("#", r"\#"), ("_", r"\_"), ("$", r"\$")]:
            s = s.replace(a, b)
        for a, b in [("±", r"\ensuremath{\pm}"), ("µ", r"\ensuremath{\mu}"), ("→", r"\ensuremath{\rightarrow}"),
                     ("×", r"\ensuremath{\times}"), ("–", "--"), ("—", "---")]:
            s = s.replace(a, b)
        s = re.sub(r"(\d) (V|ms|s|mm|Hz|kHz|kB|MHz|ns)\b", r"\1~\2", s)
        s = re.sub(r"(\d) (\\ensuremath\{\\mu\}s)", r"\1~\2", s)
        s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", s)
        s = re.sub(r"(?<![\w*])\*(.+?)\*(?!\w)", r"\\textit{\1}", s)
        def put(m):
            t, u = links[int(m.group(1))]
            return r"\href{%s}{%s}" % (u, esc(t))
        return re.sub(r"\x00(\d+)\x00", put, s)

    pre = preamble.read_text(encoding="utf-8").split(r"\begin{document}")[0]
    pre = pre.replace("bottom=9mm", "bottom=11mm").replace(r"\usepackage{enumitem", "\\usepackage{needspace}\n\\usepackage{enumitem")
    o = [pre, r"\begin{document}"]

    lines = [l.rstrip() for l in text.splitlines()]
    i = 0
    in_list = False
    section = None
    def close():
        nonlocal in_list
        if in_list:
            o.append(r"\end{itemize}"); in_list = False

    # header
    name = next(l for l in lines if l.startswith("# "))[2:]
    after = lines[lines.index("# " + name) + 1:]
    hdr = [l for l in after[:next((k for k, l in enumerate(after) if l.startswith("## ")), len(after))] if l.strip()]
    tagline = hdr[0].strip("*") if hdr else ""
    rest = hdr[1:]
    links = [u for l in rest for _, u in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", l)]
    plain = [re.sub(r"\s*·?\s*\[[^\]]+\]\([^)]+\)", "", l).strip(" ·") for l in rest]
    o.append(r"\begin{center}")
    o.append(r"{\Huge\scshape %s}\\[3pt]" % esc(name))
    if tagline:
        o.append(r"{\small %s}\\[2pt]" % esc(tagline))
    for l in plain:
        if l:
            o.append(r"{\small %s}\\[1pt]" % esc(l))
    if links:
        o.append(r"{\small %s}" % r" \enspace|\enspace ".join(
            r"\href{%s}{%s}" % (u, esc(re.sub(r"^https?://(www\.)?", "", u))) for u in links))
    o.append(r"\end{center}\vspace{-6pt}")

    start = next(k for k, l in enumerate(lines) if l.startswith("## "))
    for l in lines[start:]:
        if not l.strip() or l.strip() == "---":
            continue
        if l.startswith("## "):
            close(); section = l[3:]
            o.append(r"\needspace{7\baselineskip}"); o.append(r"\section*{%s}" % esc(section)); pending = None; continue
        if l.startswith("### "):
            close()
            title = l[4:]
            o.append("%%ENTRY%%" + title); continue
        if o[-1].startswith("%%ENTRY%%"):
            title = o.pop()[9:]
            meta = l
            if "|" in title:  # experience: Org | Role
                org, role = [x.strip() for x in title.split("|", 1)]
                loc, dates = [x.strip() for x in meta.split("·", 1)] if "·" in meta else ("", meta)
                if section in EXPERIENCE_SECTIONS:
                    parts = [x.strip() for x in meta.split("·")]
                    dates = parts[-1]; sub = " · ".join([org] + parts[:-1])
                    o.append(r"\cventry{%s}{%s}{%s}" % (esc(role), esc(dates), esc(sub)))
                    continue
            if section in EDUCATION_SECTIONS and "—" in title:
                uni, deg = [x.strip() for x in title.split("—", 1)]
                parts = [x.strip() for x in meta.split("·")]
                o.append(r"\cventry{%s}{%s}{%s}" % (esc(deg), esc(parts[0]), esc(" · ".join([uni] + parts[1:]))))
                continue
            parts = [x.strip() for x in meta.split("·")]
            date_idx = next((k for k, p in enumerate(parts) if re.search(r"\b20\d\d\b", p) and re.match(r"^(presented )?[A-Z][a-z]+", p) and any(m in p for m in MONTHS)), None)
            dates = parts.pop(date_idx) if date_idx is not None else ""
            o.append(r"\cventry{%s}{%s}{%s}" % (esc(title), esc(dates), esc(" · ".join(parts))))
            continue
        if l.startswith("- "):
            if not in_list:
                o.append(r"\begin{itemize}"); in_list = True
            o.append(r"\cvbullet{%s}" % esc(l[2:].strip())); continue
        close()
        if section == "Skills" and l.startswith("**"):
            m = re.match(r"\*\*(.+?):\*\*\s*(.*)", l)
            if not o[-1].startswith(r"\begin{tabularx}") and not o[-1].endswith(r"\\"):
                o.append(r"\begin{tabularx}{\textwidth}{@{}l >{\raggedright\arraybackslash}X@{}}")
            o.append(r"\textbf{%s} & %s \\" % (esc(m.group(1)), esc(m.group(2)))); continue
        if l.startswith("**") and l.endswith("**"):
            o.append(r"\vspace{3pt}\textbf{%s}\par" % esc(l.strip("*"))); continue
        o.append(esc(l) + r"\par")

    close()
    # close skills table
    res = []
    for k, l in enumerate(o):
        res.append(l)
        if l.endswith(r" \\") and (k + 1 == len(o) or not o[k + 1].endswith(r" \\")):
            res.append(r"\end{tabularx}")
    o = res
    # spacing between entries
    final = []
    for l in o:
        if l.startswith(r"\cventry") and final and final[-1] == r"\end{itemize}":
            final.append(r"\vspace{3pt}")
        if l.startswith(r"\cventry"):
            final.append(r"\needspace{5\baselineskip}")
        final.append(l)
    final.append(r"\end{document}")
    out.write_text("\n".join(final) + "\n", encoding="utf-8")
    return out


def build(src: Path, pdf: Path) -> Path:
    from breadquest.cv import latex_cv
    pdf.parent.mkdir(parents=True, exist_ok=True)
    tex = pdf.with_suffix(".tex")
    to_tex(src, tex)
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([latex_cv.TECTONIC, "--chatter", "minimal", "--outdir", tmp, str(tex)],
                           capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"tectonic failed:\n{r.stderr[-2000:]}")
        Path(tmp, tex.stem + ".pdf").replace(pdf)
    return pdf


def main(argv=None):
    default = ws.HOME / "resume" / "master-long.md"
    p = argparse.ArgumentParser(prog="breadquest cv long")
    p.add_argument("--source", type=Path, default=default if default.exists() else ws.path("master_cv"))
    p.add_argument("--pdf", type=Path, default=ws.output("cv", f"CV_{ws.FILE_NAME.replace(' ', '_')}_long.pdf"))
    a = p.parse_args(argv)
    print(f"wrote {build(a.source, a.pdf)}")


if __name__ == "__main__":
    main()
