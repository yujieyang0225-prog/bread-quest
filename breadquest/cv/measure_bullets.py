#!/usr/bin/env python3
"""Measure draft CV bullets at the one-page CV width before proposing them.

Usage (from anywhere):
    python3 -m breadquest.cv.measure_bullets "Draft bullet one …" "Draft bullet two …"
Prints the number of rendered lines per bullet (the format allows at most two) and any repeated opening verb.
`**bold**` is rendered as in the real CV. It needs Tectonic (LaTeX), like the CV build.
"""
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("latex_cv", HERE / "latex_cv.py")
bc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bc)


def main():
    drafts = sys.argv[1:]
    if not drafts:
        raise SystemExit(__doc__)
    md = ("# Test\n\n**Tag**\n\nCity\n\n## Engineering Experience\n\n**Org | Working Student**  \n"
          "City · July 2021–October 2025\n\n" + "".join(f"- {t} [X{i}]\n" for i, t in enumerate(drafts)))
    d = tempfile.mkdtemp()
    src, out = os.path.join(d, "m.md"), os.path.join(d, "m.tex")
    with open(src, "w", encoding="utf-8") as f:
        f.write(md)
    bc.build_tex(src, out, one_page=True, keep_ids=[f"X{i}" for i in range(len(drafts))])
    rows = bc.compile_tex(out)[1]
    for n, text in rows:
        flag = "" if n <= bc.MAX_BULLET_LINES else "  <-- too long"
        print(f"{n} line(s){flag} | {text}")
    rep = bc.repeated_openers([t for _, t in rows])
    if rep:
        print("repeated opening verbs:", rep)


if __name__ == "__main__":
    main()
