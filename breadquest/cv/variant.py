#!/usr/bin/env python3
"""General CV variants from the master CV: one one-page CV per direction, without a specific job ad.

    python3 -m breadquest cv variant output/cv/variants/AI_Data_Spec.json [--out-dir DIR]

Spec (JSON): name (file name without .pdf), tagline, keep (evidence IDs in display order), skills (rows
[label, value], master terms only, or terms in resume/skill-terms.md), optional profile.
The variant source is written next to the PDF as <name>_Source.md; never hand-edit it: edit the master or the spec.
Use it for career fairs, LinkedIn, recruiters and open applications; job ads get a tailored CV (`app new`).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from breadquest import ws  # noqa: E402
from breadquest.cv.tailor import skills_ids  # noqa: E402


def build(spec: dict, out: Path, master: Path | None = None) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    text = (master or ws.path("master_cv")).read_text(encoding="utf-8")
    if spec.get("skills"):
        body = "  \n".join(f"**{k}:** {v}" for k, v in spec["skills"]) + f" {skills_ids(spec['skills'])}\n"
        text, n = re.subn(r"^## Skills\n.*?(?=^## |\Z)", lambda m: "## Skills\n\n" + body + "\n", text,
                          count=1, flags=re.M | re.S)
        if n != 1:
            raise SystemExit("no Skills section in the master CV")
    name = spec["name"]
    src = out / f"{name}_Source.md"
    src.write_text(text, encoding="utf-8")
    pdf = out / f"{name}_1page.pdf"
    cmd = [sys.executable, str(Path(__file__).with_name("latex_cv.py")), "--master", str(src), "--one-page",
           "--keep", spec["keep"], "--tagline", spec["tagline"], "--name", name,
           "--tex", str(out / f"{name}_1page.tex"), "--pdf", str(pdf)]
    if spec.get("profile"):
        cmd += ["--profile", spec["profile"]]
    subprocess.run(cmd, check=True)
    return pdf


def main(argv=None):
    p = argparse.ArgumentParser(prog="breadquest cv variant")
    p.add_argument("spec", type=Path)
    p.add_argument("--out-dir", type=Path, default=ws.output("cv"))
    a = p.parse_args(argv)
    print(f"wrote {build(json.loads(a.spec.read_text(encoding='utf-8')), a.out_dir)}")


if __name__ == "__main__":
    main()
