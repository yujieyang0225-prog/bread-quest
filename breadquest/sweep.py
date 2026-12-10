"""Search-engine sweep and feed discovery.

The daily agent runs a rotating set of web searches (`config/sweep.toml` in the workspace) with its own WebSearch
tool; this module plans the queries, records each verified hit in the registry, logs every query for the
coverage audit, and turns job boards found in the results into permanent feeds in `sources.toml`.

Search results are leads only. A hit counts as open (`employer_live`) only after the agent has opened the
employer's own page; otherwise it is `third_party_only`.
"""

import datetime as dt
import json
import re
import tomllib
from pathlib import Path

from . import db, rules, run, sources, ws

ROOT = ws.HOME
SWEEP_CONFIG = ws.config("sweep.toml")
PLATFORMS_CONFIG = ws.config("platforms.toml")


# ---------- plan ----------

def load(path: Path = SWEEP_CONFIG) -> dict:
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    ids = [q["id"] for q in cfg["queries"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate query id in sweep.toml")
    return cfg


def plan(cfg: dict, today: dt.date, n: int | None = None) -> list[dict]:
    """Today's queries: a window that moves by n each day, so the whole list runs every len/n days."""
    groups: dict[str, list] = {}
    for q in cfg["queries"]:
        groups.setdefault(q.get("group", ""), []).append(q)
    queries = []                                   # interleave groups so every day mixes ats, board and field
    for i in range(max(len(g) for g in groups.values())):
        queries += [g[i] for g in groups.values() if i < len(g)]
    n = min(n or cfg.get("per_day", 12), len(queries))
    start = (today.toordinal() * n) % len(queries)
    return [queries[(start + i) % len(queries)] for i in range(n)]


def platforms(path: Path = PLATFORMS_CONFIG) -> list[dict]:
    """Job-platform searches (LinkedIn, StepStone, Indeed, Xing) the agent reads in the built-in browser. Every search runs every day: one list page each."""
    with open(path, "rb") as f:
        rows = tomllib.load(f)["searches"]
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate search id in platforms.toml")
    for r in rows:
        if not r["id"].startswith("platform-"):
            raise ValueError(f"platform search id must start with 'platform-': {r['id']}")
    return rows


# ---------- hits ----------

def add_hit(con, today: dt.date, query_id: str, employer: str, title: str, url: str, city: str | None = None,
            req_id: str | None = None, category: str | None = None, employer_page: bool = False,
            posted: str | None = None, cfg: dict | None = None) -> dict:
    """Register one verified search hit. Returns {result: new|matched|excluded, key, reason}."""
    cfg = cfg or run.load_config()
    source = f"websearch:{query_id}"
    p = sources.Posting(source, url, employer, title.strip(), url, employer_page, city=city, req_id=req_id,
                        posted=posted, apply_url=url if employer_page else None)
    s = rules.screen(p.title, city, None, None, cfg["search"])
    if s["category"] is None and category:          # the agent read the posting and confirmed a student role
        s = rules.screen(f"{category.replace('_', ' ')} {p.title}", city, None, None, cfg["search"])
    status = "employer_live" if employer_page else "third_party_only"
    evidence = f"Found by web search ({query_id}); " + ("verified on the employer's page" if employer_page else "job-board page only")
    existing = [dict(r) for r in con.execute("SELECT * FROM jobs")]
    hit = run.match(existing, p)

    def note(result, key, why):
        con.execute("INSERT INTO sweep_hits (hit_date, query_id, job_key, result, url, note) VALUES (?, ?, ?, ?, ?, ?)",
                    (today.isoformat(), query_id, key, result, url, why))
        con.commit()
        return {"result": result, "key": key, "reason": why}

    if hit:
        # Employer evidence may upgrade the status; a job-board sighting never downgrades it.
        if employer_page or hit["status"] == "unknown":
            db.touch(con, hit["key"], status, source, url, evidence)
        return note("matched", hit["key"], f"already tracked ({hit['triage']})")
    if s["excluded"]:
        return note("excluded", None, s["excluded"])
    key = run._new_key(con, p)
    fields = dict(employer=employer, title=p.title, req_id=req_id, category=category or s["category"], city=city,
                  area=s["area"], lane=s["lane"], source_url=url, first_seen_at=today.isoformat(), first_seen_src=source,
                  triage="lead", fit_notes="; ".join(s["flags"]) or None)
    if employer_page:
        fields.update(official_url=url, apply_url=url, employer_posted_at=posted)
    else:
        fields.update(board_posted_at=posted)
    db.upsert_job(con, key, **{k: v for k, v in fields.items() if v is not None})
    db.observe(con, key, status, source, url, evidence)
    return note("new", key, "; ".join(s["flags"]))


def add_batch(con, today: dt.date, query_id: str, hits: list[dict], cfg: dict | None = None) -> list[dict]:
    """Register many list-page hits at once (one JSON object per hit: employer, title, url, optional city,
    posted, category). Board-only: a platform list page is never the employer's own page."""
    cfg = cfg or run.load_config()
    out = []
    for h in hits:
        missing = [k for k in ("employer", "title", "url") if not str(h.get(k) or "").strip()]
        if missing:
            out.append({"result": "skipped", "key": None, "reason": f"missing {', '.join(missing)}", "title": h.get("title")})
            continue
        r = add_hit(con, today, query_id, h["employer"].strip(), h["title"], h["url"].strip(), h.get("city"),
                    h.get("req_id"), h.get("category"), False, h.get("posted"), cfg)
        out.append({**r, "title": h["title"]})
    return out


def log_query(con, today: dt.date, query_id: str, results: int, error: str | None = None,
              reports: Path = run.REPORTS, note: str | None = None) -> dict:
    """Record one executed query (for the audit) and append it to today's sweep-log.md."""
    source = f"websearch:{query_id}"
    counts = dict(con.execute("SELECT result, COUNT(*) FROM sweep_hits WHERE query_id = ? AND hit_date = ? GROUP BY result",
                              (query_id, today.isoformat())).fetchall())
    new, matched = counts.get("new", 0), counts.get("matched", 0)
    db.record_source_run(con, today.isoformat(), source, error is None, results, new, None, error)
    con.commit()
    day = reports / today.isoformat()
    day.mkdir(parents=True, exist_ok=True)
    log = day / "sweep-log.md"
    if not log.exists():
        log.write_text(f"# Search sweep {today.isoformat()}\n\n| Query | Results examined | New roles | Already tracked | Note |\n"
                       "|---|---|---|---|---|\n", encoding="utf-8")
    with open(log, "a", encoding="utf-8") as f:
        text = "; ".join(x for x in (f"ERROR: {error}" if error else "", note or "") if x)
        f.write(f"| {query_id} | {results} | {new} | {matched} | {text.replace('|', '/')} |\n")
    return {"query": query_id, "results": results, "new": new, "matched": matched}


# ---------- feed discovery ----------

BOARD_PATTERNS = [
    ("greenhouse", re.compile(r"boards-api\.greenhouse\.io/v1/boards/([A-Za-z0-9_-]+)")),
    ("greenhouse", re.compile(r"(?:job-boards|boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([A-Za-z0-9_-]+)")),
    ("ashby", re.compile(r"jobs\.ashbyhq\.com/([A-Za-z0-9._-]+)")),
    ("lever", re.compile(r"jobs\.(eu\.)?lever\.co/([A-Za-z0-9._-]+)")),
    ("personio", re.compile(r"([a-z0-9-]+)\.jobs\.personio\.(?:de|com)")),
    ("smartrecruiters", re.compile(r"(?:jobs|careers)\.smartrecruiters\.com/([A-Za-z0-9_-]+)")),
    ("recruitee", re.compile(r"([a-z0-9-]+)\.recruitee\.com")),
    ("bamboohr", re.compile(r"([a-z0-9-]+)\.bamboohr\.com")),
    ("workday", re.compile(r"([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com/(?:wday/cxs/[a-z0-9-]+/)?(?:[a-z]{2}-[A-Z]{2}/)?([A-Za-z0-9_-]+)")),
]
IGNORED_IDENTS = {"embed", "api", "v1", "en-us", "de-de", "jobs", "job", "careers", "wday"}


def detect(url: str, name: str | None = None) -> dict | None:
    """Turn a job URL into an employer feed config, or None if it is not a supported job-board system."""
    for kind, pat in BOARD_PATTERNS:
        m = pat.search(url or "")
        if not m:
            continue
        name = name or "?"
        if kind == "greenhouse":
            ident = m.group(1)
            cfg = {"name": name, "kind": kind, "board": ident, "complete": True}
        elif kind == "ashby":
            ident = m.group(1)
            cfg = {"name": name, "kind": kind, "board": ident, "complete": True}
        elif kind == "lever":
            ident = m.group(2)
            cfg = {"name": name, "kind": kind, "company": ident, "complete": True}
            if m.group(1):
                cfg["region"] = "eu"
        elif kind == "personio":
            ident = m.group(1)
            cfg = {"name": name, "kind": kind, "slug": ident, "complete": True}
        elif kind == "smartrecruiters":
            ident = m.group(1)
            cfg = {"name": name, "kind": kind, "company": ident, "complete": True}
        elif kind == "recruitee":
            ident = m.group(1)
            cfg = {"name": name, "kind": kind, "url": f"https://{ident}.recruitee.com/api/offers/", "complete": True}
        elif kind == "bamboohr":
            ident = m.group(1)
            cfg = {"name": name, "kind": kind, "slug": ident, "complete": True}
        else:  # workday
            tenant, wd, site = m.groups()
            ident = f"{tenant}/{site}"
            cfg = {"name": name, "kind": kind,
                   "url": f"https://{tenant}.{wd}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs",
                   "site": f"https://{tenant}.{wd}.myworkdayjobs.com/en-US/{site}",
                   "search": ["Working Student", "Werkstudent", "Intern", "Praktikum"], "complete": False}
        if ident.lower() in IGNORED_IDENTS:
            return None
        cfg["_ident"] = ident
        return cfg
    return None


def _feed_identity(cfg: dict) -> str:
    """Workday and Recruitee feeds are named after the company in source ids, so compare their URLs instead."""
    if cfg["kind"] in ("workday", "recruitee"):
        return cfg["kind"] + ":" + cfg["url"].lower().rstrip("/")
    return sources.source_id(cfg).lower()


def tracked(cfg: dict, config: dict) -> bool:
    ident = _feed_identity(cfg)
    return any(e["kind"] == cfg["kind"] and _feed_identity(e) == ident for e in config.get("employers", []))


def probe(cfg: dict, config: dict, fetch=sources.http_fetch, today: dt.date | None = None) -> dict:
    """Fetch the feed once. Returns {ok, count, student_roles: [titles screened in for the search area], error}."""
    fn = sources.ADAPTERS[cfg["kind"]]
    clean = {k: v for k, v in cfg.items() if not k.startswith("_")}
    try:
        got = fn(clean, fetch, today or dt.date.today()) if cfg["kind"] == "workday" else fn(clean, fetch)
    except sources.SourceError as e:
        return {"ok": False, "count": 0, "student_roles": [], "error": str(e)}
    keep = [p.title for p in got
            if not rules.screen(p.title, p.city, p.lat, p.lon, config["search"], employer_feed=True)["excluded"]]
    return {"ok": True, "count": len(got), "student_roles": keep, "error": None}


def toml_block(cfg: dict, added: str, via: str | None) -> str:
    lines = ["", "[[employers]]"]
    for k, v in cfg.items():
        if k.startswith("_"):
            continue
        lines.append(f"{k} = {json.dumps(v, ensure_ascii=False)}" if not isinstance(v, bool) else f"{k} = {str(v).lower()}")
    lines.append(f'added = "{added}"')
    if via:
        lines.append(f"added_via = {json.dumps(via, ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def add_feed(con, url: str, name: str, via: str | None = None, config_path: Path = run.CONFIG,
             fetch=sources.http_fetch, require_student_roles: bool = False) -> dict:
    """Detect the board behind `url`, probe it, and append it to sources.toml unless it is already tracked."""
    cfg = detect(url, name)
    if cfg is None:
        return {"action": "not_a_board", "detail": "no supported job-board system in this URL"}
    config = run.load_config(config_path)
    ident = cfg["_ident"]
    if tracked(cfg, config):
        db.record_discovery(con, cfg["kind"], ident, name, via, "already_tracked")
        con.commit()
        return {"action": "already_tracked", "detail": sources.source_id(cfg)}
    result = probe(cfg, config, fetch)
    if not result["ok"]:
        db.record_discovery(con, cfg["kind"], ident, name, via, "probe_failed", result["error"])
        con.commit()
        return {"action": "probe_failed", "detail": result["error"]}
    if require_student_roles and not result["student_roles"]:
        db.record_discovery(con, cfg["kind"], ident, name, via, "no_matching_roles", f"{result['count']} postings")
        con.commit()
        return {"action": "no_matching_roles", "detail": f"{result['count']} postings, none in the search area and categories"}
    with open(config_path, "a", encoding="utf-8") as f:
        f.write(toml_block(cfg, dt.date.today().isoformat(), via))
    run.load_config(config_path)        # fail loudly if the file no longer parses
    db.record_discovery(con, cfg["kind"], ident, name, via, "added",
                        f"{result['count']} postings, {len(result['student_roles'])} matching roles")
    con.commit()
    return {"action": "added", "detail": f"{sources.source_id(cfg)}: {result['count']} postings, "
                                         f"{len(result['student_roles'])} pass the area and category screen",
            "student_roles": result["student_roles"][:10]}
