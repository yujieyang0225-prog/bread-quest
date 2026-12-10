"""Daily collection run: fetch every source, screen titles, register new roles, detect removals.

Writes output/reports/<date>/candidates.json (input for the daily agent) and run-log.md
(what each source returned, so coverage gaps are visible). Nothing here judges real fit or
sends email; the agent does that after reading the full job descriptions.
"""

import datetime as dt
import json
import re
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

from . import db, rules, sources, ws

ROOT = ws.HOME
CONFIG = ws.config("sources.toml")
REPORTS = ws.output("reports")
STATUS_RANK = {"employer_live": 3, "employer_page_only": 2, "third_party_only": 1, "unknown": 0}


def load_config(path=CONFIG):
    """sources.toml, with the profile's search choices and lanes.json merged into [search]."""
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    search = cfg.setdefault("search", {})
    for k, v in ws.SEARCH.items():
        search.setdefault(k, v)
    lanes = Path(path).parent / "lanes.json"
    if lanes.exists() and "lanes" not in search:
        search.update(json.loads(lanes.read_text(encoding="utf-8")))
    return cfg


def _existing(con):
    return [dict(r) for r in con.execute("SELECT * FROM jobs")]


def _resolve(existing, r):
    """Follow 'Duplicate of KEY' to the job a duplicate was merged into."""
    for _ in range(5):
        reason = r["triage_reason"] or ""
        if not reason.startswith("Duplicate of "):
            return r
        target = reason.removeprefix("Duplicate of ").strip()
        r = next((x for x in existing if x["key"] == target), r)
    return r


def _other_live_posting(r, p, listed_today):
    """True when r is a different posting the same feed lists today under another id and another title.
    Example: an employer lists "LLM Inference Performance" and "LLM Quantization & Inference Performance"
    side by side; the titles are ~90 % alike but they are two jobs. (Same title at two ids = parallel openings
    of one job, kept as one record.)"""
    return bool(listed_today and r["feed_id"] == p.source and r["feed_ref"] and r["feed_ref"] != p.feed_ref
                and (r["feed_id"], r["feed_ref"]) in listed_today
                and rules.norm_title(r["title"]) != rules.norm_title(p.title))


def match(existing, p, listed_today=None):
    tok = rules.employer_token(p.employer)
    for r in existing:
        if r["feed_id"] and r["feed_id"] == p.source and r["feed_ref"] == p.feed_ref:
            return _resolve(existing, r)
    same_employer = [r for r in existing if rules.employer_token(r["employer"]) == tok
                     and not _other_live_posting(r, p, listed_today)]
    if p.req_id:
        for r in same_employer:
            if r["req_id"] and r["req_id"].lower() == p.req_id.lower():
                return _resolve(existing, r)
    for r in same_employer:
        if rules.same_job(r["title"], p.title):
            return _resolve(existing, r)
    return None


def _age(posted, today):
    try:
        return (today - dt.date.fromisoformat(posted)).days
    except (TypeError, ValueError):
        return None


def freshness(posted, today, scfg):
    age = _age(posted, today)
    if age is None:
        return "undated"
    if age <= scfg["fresh_days"]:
        return "fresh"
    if age <= scfg["recent_days"]:
        return "recent"
    return "older"


def _new_key(con, p):
    employer = p.employer if p.employer_feed else rules.employer_token(p.employer) or p.employer
    ref = p.req_id or p.feed_ref
    key = f"{rules.slug(employer)}:{rules.slug(ref)[:60]}"
    n = 2
    while con.execute("SELECT 1 FROM jobs WHERE key = ?", (key,)).fetchone():
        key = f"{key.rsplit('~', 1)[0]}~{n}"
        n += 1
    return key


def collect(cfg, fetch, today):
    postings, coverage = [], []
    if cfg.get("ba"):                    # German Federal Employment Agency; leave the block out elsewhere
        try:
            ba = sources.ba(cfg["ba"], fetch)
            postings += ba
            coverage.append({"source": "ba", "ok": True, "count": len(ba)})
        except sources.SourceError as e:
            coverage.append({"source": "ba", "ok": False, "count": 0, "error": str(e)})
    for ecfg in cfg.get("employers", []):
        sid = sources.source_id(ecfg)
        try:
            fn = sources.ADAPTERS[ecfg["kind"]]
            got = fn(ecfg, fetch, today) if ecfg["kind"] == "workday" else fn(ecfg, fetch)
            if ecfg.get("strict_titles"):   # big employers with many non-technical roles: screen titles like a job board
                for p in got:
                    p.extra["strict_titles"] = True
            postings += got
            coverage.append({"source": sid, "employer": ecfg["name"], "ok": True, "count": len(got),
                             "complete": ecfg.get("complete", False)})
        except sources.SourceError as e:
            coverage.append({"source": sid, "employer": ecfg["name"], "ok": False, "count": 0, "error": str(e)})
    return postings, coverage


def register(con, postings, cfg, today):
    """Screen postings and upsert the ones that pass.

    Returns (new, resighted, excluded_counts, seen_by_feed, reposts). A repost is a tracked role that an employer
    feed lists again after it was removed or closed, or under a new id while the old id is gone from that feed.
    Two ids with the same title listed on the same day are parallel openings, not a repost (rule from career-ops'
    detect-reposts.mjs)."""
    scfg = cfg["search"]
    existing = _existing(con)
    new, resighted, excluded, reposts = [], [], Counter(), []
    seen_by_feed = defaultdict(set)
    listed_today = {(p.source, p.feed_ref) for p in postings if p.employer_feed}
    # Employer postings first, so a job-board copy of the same role matches the employer's record.
    for p in sorted(postings, key=lambda p: not p.employer_feed):
        s = rules.screen(p.title, p.city, p.lat, p.lon, scfg, p.hint,
                         employer_feed=p.employer_feed and not p.extra.get("strict_titles"))
        hit = match(existing, p, listed_today if p.employer_feed else None)
        if s["excluded"] and not hit:
            excluded[s["excluded"].split(" (")[0]] += 1
            continue
        status = "employer_live" if p.employer_feed else "third_party_only"
        evidence = (f"Listed in {p.source}" + (f", posted {p.posted}" if p.posted else "") +
                    (f", hours {p.hours}" if p.hours else "") + (f", type {p.hint}" if p.hint else ""))
        if hit is None:
            key = _new_key(con, p)
            fields = dict(
                employer=p.employer, title=p.title, req_id=p.req_id, category=s["category"], city=p.city, area=s["area"],
                weekly_hours=p.hours, lane=s["lane"], source_url=p.url, first_seen_at=today.isoformat(),
                first_seen_src=p.source, triage="lead", fit_notes="; ".join(s["flags"]) or None,
            )
            if p.employer_feed:
                fields.update(official_url=p.url, apply_url=p.apply_url, employer_posted_at=p.posted,
                              feed_id=p.source, feed_ref=p.feed_ref)
            else:
                fields.update(board_posted_at=p.posted)
            db.upsert_job(con, key, **{k: v for k, v in fields.items() if v is not None})
            db.observe(con, key, status, p.source, p.url, evidence)
            row = dict(con.execute("SELECT * FROM jobs WHERE key = ?", (key,)).fetchone())
            existing.append(row)
            new.append({"key": key, "employer": p.employer, "title": p.title, "category": s["category"], "lane": s["lane"],
                        "area": s["area"], "city": p.city, "posted": p.posted,
                        "posted_kind": "employer" if p.employer_feed else "job board",
                        "freshness": freshness(p.posted, today, scfg), "url": p.url, "source": p.source,
                        "hours": p.hours, "flags": s["flags"], "prescore": s["prescore"]})
        else:
            key = hit["key"]
            updates = {}
            repost = None
            if p.employer_feed:
                same_feed = hit["feed_id"] == p.source
                if hit["status"] in ("removed", "closed"):
                    repost = f"re-listed after it was {hit['status']} ({(hit['status_checked_at'] or '')[:10]})"
                elif (same_feed and hit["feed_ref"] and hit["feed_ref"] != p.feed_ref
                      and (p.source, hit["feed_ref"]) not in listed_today):
                    repost = f"listed again under a new id ({hit['feed_ref']} → {p.feed_ref})"
                if repost and same_feed and hit["feed_ref"] != p.feed_ref:
                    updates["feed_ref"] = p.feed_ref
                if not hit["feed_id"]:
                    updates.update(feed_id=p.source, feed_ref=p.feed_ref)
                if not hit["official_url"]:
                    updates["official_url"] = p.url
                if not hit["apply_url"] and p.apply_url:
                    updates["apply_url"] = p.apply_url
                if not hit["employer_posted_at"] and p.posted:
                    updates["employer_posted_at"] = p.posted
            elif not hit["board_posted_at"] and p.posted:
                updates["board_posted_at"] = p.posted
            if not hit["lane"] and s["lane"]:
                updates["lane"] = s["lane"]
            if updates:
                db.upsert_job(con, key, **updates)
                hit.update(updates)
            current = hit["status"]
            if repost:
                db.observe(con, key, "employer_live", p.source, p.url, f"Repost: {repost}" + (f", posted {p.posted}" if p.posted else ""))
                reposts.append({"key": key, "employer": hit["employer"], "title": hit["title"], "what": repost,
                                "first_seen": hit["first_seen_at"], "user_action": hit["user_action"], "url": p.url})
                hit["status"] = "employer_live"
                current = "employer_live"
            # A job-board sighting never overrides employer evidence (including an employer removal).
            if p.employer_feed or STATUS_RANK.get(current, -1) < STATUS_RANK[status] and current not in ("removed", "closed"):
                if db.touch(con, key, status, p.source, p.url, evidence):
                    resighted.append({"key": key, "from": current, "to": status, "title": hit["title"], "employer": hit["employer"]})
                    hit["status"] = status
        if p.employer_feed:
            seen_by_feed[p.source].add(key)
    return new, resighted, excluded, seen_by_feed, reposts


def detect_removals(con, cfg, coverage, seen_by_feed):
    ok = {c["source"] for c in coverage if c["ok"]}
    removed = []
    for ecfg in cfg.get("employers", []):
        sid = sources.source_id(ecfg)
        if not ecfg.get("complete") or sid not in ok:
            continue
        for r in con.execute("SELECT key, employer, title FROM jobs WHERE feed_id = ? AND status = 'employer_live'", (sid,)):
            if r["key"] not in seen_by_feed[sid]:
                db.observe(con, r["key"], "removed", sid, evidence=f"No longer listed in the employer's complete feed {sid}")
                removed.append(dict(r))
    return removed


def recheck(con, fetch, skip_feeds):
    """Spot-check tracked roles that no complete feed covered today. Only hard evidence changes status."""
    results = []
    rows = con.execute(
        "SELECT * FROM jobs WHERE status NOT IN ('removed', 'closed') AND official_url IS NOT NULL"
        " AND (triage IN ('shortlist', 'candidate') OR user_action NOT IN ('none'))").fetchall()
    for r in rows:
        if r["feed_id"] in skip_feeds or "arbeitsagentur.de" in r["official_url"]:
            continue
        url = r["official_url"]
        m = re.search(r"jobs\.infineon\.com/careers\?pid=(\d+)", url)
        if m:
            url = f"https://jobs.infineon.com/api/apply/v2/jobs/{m.group(1)}?domain=infineon.com"
        try:
            code, text = fetch(url)
        except sources.SourceError as e:
            results.append({"key": r["key"], "result": f"error: {e}"})
            continue
        if code in (404, 410):
            db.observe(con, r["key"], "removed", "recheck", url, f"HTTP {code}", code)
            results.append({"key": r["key"], "result": f"removed (HTTP {code})"})
        elif m and code == 200 and '"name"' in text:
            db.touch(con, r["key"], "employer_live", "eightfold-api", url, "Infineon careers API still returns the job")
            results.append({"key": r["key"], "result": "live (Infineon API)"})
        else:
            results.append({"key": r["key"], "result": f"HTTP {code}, status unchanged"})
    return results


def first_seen_today(con, cfg, today):
    """All non-excluded jobs first seen today, so re-running the same day gives the same list."""
    out = []
    for r in con.execute("SELECT * FROM jobs WHERE first_seen_at = ? AND triage != 'excluded'", (today.isoformat(),)):
        s = rules.screen(r["title"], r["city"], None, None, cfg["search"])
        posted = r["employer_posted_at"] or r["board_posted_at"]
        out.append({"key": r["key"], "employer": r["employer"], "title": r["title"], "category": r["category"],
                    "lane": r["lane"] or s["lane"], "area": r["area"], "city": r["city"], "posted": posted,
                    "posted_kind": "employer" if r["employer_posted_at"] else ("job board" if posted else None),
                    "freshness": freshness(posted, today, cfg["search"]), "url": r["official_url"] or r["source_url"],
                    "source": r["first_seen_src"], "hours": r["weekly_hours"], "triage": r["triage"],
                    "flags": [f for f in (r["fit_notes"] or "").split("; ") if f], "prescore": s["prescore"]})
    return out


def deadlines(con, today, days=7):
    end = (today + dt.timedelta(days=days)).isoformat()
    return [dict(r) for r in con.execute(
        "SELECT key, employer, title, deadline, deadline_src, user_action FROM jobs"
        " WHERE deadline IS NOT NULL AND deadline >= ? AND deadline <= ? AND status NOT IN ('removed','closed')"
        " ORDER BY deadline", (today.isoformat(), end))]


def run(con, cfg=None, fetch=sources.http_fetch, today=None, out_root=REPORTS):
    cfg = cfg or load_config()
    today = today or dt.date.today()
    postings, coverage = collect(cfg, fetch, today)
    new, resighted, excluded, seen_by_feed, reposts = register(con, postings, cfg, today)
    new_by_source = Counter(j["source"] for j in new)
    for c in coverage:
        db.record_source_run(con, today.isoformat(), c["source"], c["ok"], c["count"], new_by_source.get(c["source"], 0),
                             c.get("employer"), c.get("error"))
    removed = detect_removals(con, cfg, coverage, seen_by_feed)
    complete_ok = {c["source"] for c in coverage if c["ok"] and c.get("complete")}
    rechecked = recheck(con, fetch, complete_ok)
    con.commit()

    new = first_seen_today(con, cfg, today)
    new.sort(key=lambda j: ({"fresh": 0, "recent": 1, "undated": 2, "older": 3}[j["freshness"]], -j["prescore"]))
    out = {
        "date": today.isoformat(),
        "coverage": coverage,
        "new": [j for j in new if j["freshness"] in ("fresh", "recent")],
        "new_undated": [j for j in new if j["freshness"] == "undated"],
        "new_older": [j for j in new if j["freshness"] == "older"],
        "status_changes": resighted,
        "reposts": reposts,
        "removed": removed,
        "rechecked": rechecked,
        "deadlines_7d": deadlines(con, today),
        "excluded_title_counts": dict(excluded.most_common()),
    }
    day_dir = out_root / today.isoformat()
    day_dir.mkdir(parents=True, exist_ok=True)
    (day_dir / "candidates.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    log = [f"# Collection run {today.isoformat()}", "", f"Generated {db.now()}.", "",
           "| Source | OK | Postings | Note |", "|---|---|---|---|"]
    log += [f"| {c['source']} | {'✅' if c['ok'] else '❌'} | {c['count']} | {c.get('error', 'complete feed' if c.get('complete') else '')} |"
            for c in coverage]
    log += ["", f"Roles first seen today: {len(new)} (fresh/recent {len(out['new'])}, undated {len(out['new_undated'])}, "
            f"older {len(out['new_older'])}).", f"Removed: {len(removed)}. Status upgrades: {len(resighted)}. Reposts: {len(reposts)}.",
            "", "Titles screened out: " + ", ".join(f"{k} {v}" for k, v in excluded.most_common()), ""]
    if reposts:
        log += ["## Reposts (same role listed again: often hard to fill, or an evergreen ad)", "",
                *[f"- {r['employer']} · {r['title']}: {r['what']}; first seen {r['first_seen']}" for r in reposts], ""]
    (day_dir / "run-log.md").write_text("\n".join(log))
    return out, day_dir
