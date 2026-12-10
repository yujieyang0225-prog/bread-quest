"""`setup`: create a workspace (the folder that holds one person's job search).

    python3 -m breadquest setup                         # blank templates in $BREADQUEST_HOME or ./workspace
    python3 -m breadquest setup --example munich-tech   # start from an example's search config

Never overwrites a file that exists: running it again only adds what is missing.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from . import db, ws

EXAMPLES = ws.CODE / "examples"
FOLDERS = ("applications", "output", "data")


def examples() -> list[str]:
    return sorted(p.name for p in EXAMPLES.iterdir() if p.is_dir()) if EXAMPLES.exists() else []


def run(home: Path = ws.HOME, example: str | None = None) -> list[str]:
    created = []
    src = ws.TEMPLATES / "workspace"
    for f in sorted(src.rglob("*")):
        if f.is_file():
            dest = home / f.relative_to(src)
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, dest)
                created.append(str(dest.relative_to(home)))
    if example:
        ex = EXAMPLES / example
        if not ex.is_dir():
            raise SystemExit(f"no example {example!r}; choose one of {', '.join(examples())}")
        for f in sorted(ex.iterdir()):
            if f.is_file() and f.name != "README.md":
                dest = home / "config" / f.name
                fresh = dest.exists() and (src / "config" / f.name).exists() and \
                    dest.read_bytes() == (src / "config" / f.name).read_bytes()
                if not dest.exists() or fresh:            # replace an untouched template, never your own edits
                    shutil.copyfile(f, dest)
                    created.append(f"config/{f.name} (from {example})")
    for d in FOLDERS:
        if not (home / d).exists():
            (home / d).mkdir(parents=True)
            created.append(d + "/")
    db.connect(ws.path("db") if home == ws.HOME else home / "data" / "jobs.db").close()
    return created
