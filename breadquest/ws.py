"""The workspace: where one person's job search lives, kept apart from the code.

The code never holds personal data. Everything personal (profile, CV, evidence, applications, the
registry database, mail and reports) lives in a workspace folder:

    BREADQUEST_HOME=/path/to/my-search python3 -m breadquest ...

Without the variable the workspace is ./workspace next to where you run the command.
`python3 -m breadquest setup` creates one with empty templates.

profile.toml in the workspace says who the candidate is and may move any path (an existing folder
layout can be used as it is):

    [candidate]
    name = "Alex Example"
    email = "alex@example.com"

    [paths]
    applications = "applications"
    master_cv = "resume/master.md"
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

CODE = Path(__file__).resolve().parent
TEMPLATES = CODE / "templates"
HOME = Path(os.environ.get("BREADQUEST_HOME") or Path.cwd() / "workspace").expanduser().resolve()
PROFILE_FILE = Path(os.environ.get("BREADQUEST_PROFILE") or HOME / "profile.toml").expanduser().resolve()

DEFAULT_PATHS = {
    "applications": "applications",            # one folder per application
    "master_cv": "resume/master.md",            # the one CV every application starts from
    "master_cv_de": "resume/master.de.md",      # optional German master (Lebenslauf), same evidence IDs
    "evidence": ["evidence"],                   # evidence files or folders (every CV claim cites an ID from here)
    "skill_terms": "resume/skill-terms.md",     # Skills terms backed by evidence but not in the master
    "glosses": "resume/name-glosses.md",        # project names that need a plain-words gloss on first use
    "config": "config",                         # sources.toml, sweep.toml, platforms.toml, mail_aliases.json, lanes.json
    "output": "output",                         # reports, mail, dashboard, plans
    "db": "data/jobs.db",
    "interview_prep": "interview-prep",
    "extra_evidence": [],                       # more files searched by `stories check`
}


def _load() -> dict:
    if PROFILE_FILE.exists():
        with open(PROFILE_FILE, "rb") as f:
            return tomllib.load(f)
    return {}


PROFILE = _load()
CANDIDATE = PROFILE.get("candidate", {})
NAME = CANDIDATE.get("name", "Candidate")
EMAIL = CANDIDATE.get("email", "")
FILE_NAME = CANDIDATE.get("file_name", NAME)      # used in "CV_<file_name>.pdf"
SEARCH = PROFILE.get("search", {})


def path(key: str) -> Path:
    value = PROFILE.get("paths", {}).get(key, DEFAULT_PATHS[key])
    return HOME / value


def paths(key: str) -> list[Path]:
    value = PROFILE.get("paths", {}).get(key, DEFAULT_PATHS[key])
    return [HOME / v for v in ([value] if isinstance(value, str) else value)]


def files(key: str) -> list[Path]:
    """Every file named by a path list; folders contribute their .md files."""
    out = []
    for p in paths(key):
        out += sorted(p.rglob("*.md")) if p.is_dir() else [p]
    return out


def config(name: str) -> Path:
    return path("config") / name


def output(*parts: str) -> Path:
    return path("output").joinpath(*parts)
