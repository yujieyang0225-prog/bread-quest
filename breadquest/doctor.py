"""`doctor`: one health check a new user (or their AI) runs before anything else.

Each line is OK, WARN (works, but something is missing or still a placeholder) or FAIL (a step will break), with the
fix. Nothing is changed. Exit code 1 when anything FAILs.
"""
from __future__ import annotations

import platform
import re
import shutil
import sys
import tomllib
from pathlib import Path

from . import evidence, schedule, ws

OK, WARN, FAIL = "OK", "WARN", "FAIL"
PLACEHOLDERS = ("Your Name", "you@example.com", "Your City")


def _install(pkg: str) -> str:
    system = platform.system()
    if system == "Darwin":
        return f"brew install {pkg}"
    if system == "Linux":
        return f"sudo apt install {'poppler-utils' if pkg == 'poppler' else pkg}"
    return f"install {pkg} (see docs/platforms.md)"


def checks(home: Path | None = None) -> list[tuple[str, str, str]]:
    """[(level, what, fix)]"""
    home = home or ws.HOME
    out = []
    v = sys.version_info
    out.append((OK if v >= (3, 11) else FAIL, f"Python {v.major}.{v.minor}", "" if v >= (3, 11) else "install Python 3.11+"))

    # tools
    for tool, pkg, need in (("pdftotext", "poppler", "reading PDFs (CV audit, checks)"),
                            ("pdfinfo", "poppler", "page counts"),
                            ("pdffonts", "poppler", "ATS font check"),
                            ("tectonic", "tectonic", "building the CV and letter PDFs")):
        found = shutil.which(tool) or (tool == "tectonic" and Path("/opt/homebrew/bin/tectonic").exists())
        out.append((OK if found else WARN, f"{tool} ({need})", "" if found else _install(pkg)))

    # workspace
    if not (home / "profile.toml").exists():
        out.append((FAIL, f"workspace at {home}", "run `python3 -m breadquest setup`"))
        return out
    out.append((OK, f"workspace at {home}", ""))
    try:
        prof = tomllib.loads((home / "profile.toml").read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        out.append((FAIL, "profile.toml is valid TOML", f"fix line {e.lineno}: {e}"))
        return out
    cand = prof.get("candidate", {})
    missing = [k for k in ("name", "email", "file_name") if not cand.get(k) or cand.get(k) in PLACEHOLDERS]
    out.append((WARN if missing else OK, "profile [candidate] filled in",
                f"set {', '.join(missing)} in profile.toml" if missing else ""))
    langs = cand.get("languages", [])
    no_level = [l for l in langs if not re.search(r"\b(a1|a2|b1|b2|c1|c2|native|fluent|mutterspr)", l, re.I)]
    out.append((WARN if no_level or not langs else OK, "languages have a level",
                f"write e.g. \"German (B2)\" for: {', '.join(no_level) or 'add your languages'}" if no_level or not langs else ""))

    # search area and sources
    src = home / "config" / "sources.toml"
    if not src.exists():
        out.append((FAIL, "config/sources.toml", "run `python3 -m breadquest setup` (or setup --example munich-tech)"))
    else:
        try:
            cfg = tomllib.loads(src.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as e:
            out.append((FAIL, "config/sources.toml is valid TOML", f"fix line {e.lineno}: {e}"))
            cfg = None
        if cfg is not None:
            s = cfg.get("search", {})
            placeholder = s.get("home") in ([0.0, 0.0], [0, 0]) or "Your City" in s.get("home_names", []) \
                or (cfg.get("ba") or {}).get("wo") == "Your City"
            out.append((WARN if placeholder else OK, "search area set (home, home_names, ba.wo)",
                        "tell your AI \"set my search area to <city>, <minutes> by train\"" if placeholder else ""))
            n_emp = len(cfg.get("employers", []))
            has_ba = bool(cfg.get("ba"))
            out.append((WARN if not n_emp and not has_ba else OK,
                        f"job sources: {n_emp} employer boards" + (" + Federal Employment Agency" if has_ba else ""),
                        "add employers with `feeds detect URL` / `feeds add URL --name ...`, or copy an example"
                        if not n_emp and not has_ba else ""))

    # CV and evidence
    master = ws.path("master_cv") if home == ws.HOME else home / "resume" / "master.md"
    text = master.read_text(encoding="utf-8") if master.exists() else ""
    template = not text or "[E#]" in text or "Your Name" in text
    out.append((WARN if template else OK, "master CV written from your evidence",
                "say \"onboard me\" to your AI" if template else ""))
    entries = evidence.load(home / "evidence") if (home / "evidence").exists() else []
    confirmed = sum(1 for e in entries if str(e.get("confirmed", "")).lower() in ("yes", "true"))
    out.append((WARN if not confirmed else OK, f"evidence: {len(entries)} entries, {confirmed} confirmed",
                "say \"onboard me\" (or \"continue onboarding\")" if not confirmed else ""))
    if any(re.search(r"german|deutsch", l, re.I) for l in langs):
        de = home / "resume" / "master.de.md"
        out.append((OK if de.exists() else WARN, "German master CV (for DE documents)",
                    "" if de.exists() else "say \"make a German version of my master CV\" (needed for German ads)"))

    # daily run
    st = schedule.status()
    out.append((OK if st else WARN, "daily run scheduled" + (f" ({st})" if st else ""),
                "" if st else "optional: `python3 -m breadquest schedule install --time 07:30`"))
    return out


def report(rows) -> str:
    width = max(len(w) for _, w, _ in rows)
    return "\n".join(f"{lvl:<4}  {what:<{width}}  {('→ ' + fix) if fix else ''}".rstrip() for lvl, what, fix in rows)
