#!/usr/bin/env python3
"""Apply an approved tailoring spec to one application folder.

Usage (from the repo folder):
    python3 -m breadquest.cv.tailor applications/<Company>/<Role>/ applications/<Company>/<Role>/Tailor_Spec.json
Then: python3 -m breadquest app diff FOLDER, app build FOLDER, app check FOLDER.

Only use it for changes the candidate approved (AGENTS.md, "apply"). Every bullet keeps its evidence IDs.

Spec format (JSON):
{
  "reset_source": true,                          # start from the master CV
  "section_order": ["Engineering Experience", "Selected Projects"],   # optional: move these sections first
  "rewrite": {"H6": "New text … [H6]"},          # replace the bullet whose line ends with "[H6]"
  "insert_after": {"H4": ["- New bullet … [H10]"]},   # add bullets after the one ending "[H4]"
  "skills": [["Lab", "oscilloscope, …"], ["Languages", "…"]],   # replace the Skills rows (master terms only)
  "record": {"cv_keep": "M2,M1,…", "cv_tagline": "…", "cv_profile": "…", "letter": "none"},
  "spelling": "auto"                             # optional: auto (default) = the posting's spelling, or US / UK / none
}
Keys starting with "_" are notes and are ignored. `cv_keep` lists the evidence IDs to show, in display order; a bullet
is sorted by the earliest of its IDs in that list, so put shared IDs (e.g. U15) last.
Because the source is rebuilt from the current master, re-running an old spec after the master changed can give a
slightly different CV; the frozen copy in submitted/<date>/ is always what was sent.
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from breadquest import apps, spelling  # noqa: E402

ROOT = apps.ROOT


def skills_ids(rows: list) -> str:
    """The master Skills line's evidence IDs plus the IDs of every term from the skill-terms file used here."""
    master = apps.MASTER.read_text(encoding="utf-8")
    m = re.search(r"\[([^\]]*)\]\s*$", apps._section(master, "Skills").strip())
    ids = [i.strip() for i in (m.group(1).split(",") if m else []) if i.strip()]
    text = " ".join(v for _, v in rows).lower()
    for term, term_ids in apps.skill_term_evidence().items():
        if re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text):
            ids += [i for i in term_ids if i not in ids]
    return "[" + ", ".join(ids) + "]"


def tailor(folder: Path, spec: dict) -> str:
    src = folder / "CV_Tailored_Source.md"
    if spec.get("reset_source"):
        shutil.copyfile(apps.MASTER, src)
    lines = src.read_text(encoding="utf-8").splitlines(keepends=True)
    out, done = [], set()
    for line in lines:
        stripped = line.rstrip()
        is_bullet = stripped.lstrip().startswith("- ")
        for ids, text in spec.get("rewrite", {}).items():
            if is_bullet and stripped.endswith(f"[{ids}]"):
                line = "- " + text.strip().lstrip("- ").rstrip() + "\n"
                done.add(ids)
        out.append(line)
        for ids, new in spec.get("insert_after", {}).items():
            if is_bullet and stripped.endswith(f"[{ids}]"):
                out += [n.rstrip() + "\n" for n in new]
                done.add("+" + ids)
    missing = (set(spec.get("rewrite", {})) | {"+" + k for k in spec.get("insert_after", {})}) - done
    if missing:
        raise SystemExit(f"anchors not found in the source (did the master's IDs change?): {sorted(missing)}")
    text = "".join(out)
    if spec.get("skills"):
        rows = [f"**{label}:** {value}" for label, value in spec["skills"]]
        body = "  \n".join(rows) + f" {skills_ids(spec['skills'])}\n"
        text, n = re.subn(r"^## Skills\n.*?(?=^## |\Z)", lambda m: "## Skills\n\n" + body + "\n", text,
                          count=1, flags=re.M | re.S)
        if n != 1:
            raise SystemExit("no Skills section in the source")
    if spec.get("section_order"):
        parts = re.split(r"(?m)^(## .+)$", text)
        pre = parts[0]
        secs = [(parts[i][3:].strip(), parts[i + 1]) for i in range(1, len(parts), 2)]
        want = spec["section_order"]
        absent = [w for w in want if w not in [name for name, _ in secs]]
        if absent:
            raise SystemExit(f"sections not found: {absent}")
        first = [x for w in want for x in secs if x[0] == w]
        rest = [x for x in secs if x[0] not in want]
        text = pre + "".join(f"## {name}\n{body}" for name, body in first + rest)
    for sec, order in spec.get("entry_order", {}).items():
        # entry_order: {"Selected Projects": ["Optical", "Beacon", "Atlas"]} puts entries whose bold title starts
        # with these words first, in this order; other entries keep their master order after them
        m = re.search(r"(?ms)^## " + re.escape(sec) + r"\n(.*?)(?=^## |\Z)", text)
        if not m:
            raise SystemExit(f"entry_order: section not found: {sec}")
        head, *entries = re.split(r"(?m)^(?=\*\*[^\n]*\*\*  $)", m.group(1))
        pick = []
        for w in order:
            hit = [e for e in entries if e.startswith("**" + w) and e not in pick]
            if not hit:
                raise SystemExit(f"entry_order: no entry in {sec} starts with {w!r}")
            pick.append(hit[0])
        body = head + "".join(pick + [e for e in entries if e not in pick])
        text = text[:m.start(1)] + body + text[m.end(1):]
    want = spec.get("spelling", "auto")
    if want == "auto":
        want = apps.posting_spelling(folder)
    if want in ("US", "UK"):
        text = spelling.convert(text, want)
    src.write_text(text, encoding="utf-8")
    meta, body = apps.read_record(folder)
    if spec.get("reset_source"):
        meta["cv_base_sha"] = apps.sha256(apps.MASTER)
    meta.update({k: v for k, v in spec.get("record", {}).items() if not k.startswith("_")})
    if want in ("US", "UK"):
        for k in ("cv_tagline", "cv_profile"):
            if meta.get(k):
                meta[k] = spelling.convert(meta[k], want)
    apps.write_record(folder, meta, body)
    return (f"tailored {apps.rel(folder)}: {len(spec.get('rewrite', {}))} rewritten, "
            f"{sum(len(v) for v in spec.get('insert_after', {}).values())} inserted"
            + (f", spelling {want}" if want in ("US", "UK") else ""))


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    folder = Path(sys.argv[1]).resolve()
    spec = {k: v for k, v in json.load(open(sys.argv[2], encoding="utf-8")).items() if not k.startswith("_")}
    print(tailor(folder, spec))


if __name__ == "__main__":
    main()
