"""Weekly coverage audit: is the search actually finding things, and which sources earn their keep?

Reads `source_runs` (one row per feed per run and per sweep query), `sweep_hits`, `discoveries`, `jobs` and
`observations`, and writes `output/reports/<date>/coverage-audit.md`. Run on Mondays by the daily task, or any
time with `python3 -m breadquest audit`.
"""

import datetime as dt
import re
import statistics
from collections import defaultdict
from pathlib import Path

from . import db, run, sources, sweep


def backfill_from_logs(con, reports: Path = run.REPORTS) -> int:
    """Import per-source counts from run-log.md files written before source_runs existed (idempotent)."""
    have = {r[0] for r in con.execute("SELECT DISTINCT run_date FROM source_runs")}
    added = 0
    for log in sorted(reports.glob("*/run-log.md")):
        day = log.parent.name
        if day in have:
            continue
        for src, ok, count in re.findall(r"^\| ([^|]+?) \| (✅|❌) \| (\d+) \|", log.read_text(encoding="utf-8"), re.M):
            db.record_source_run(con, day, src.strip(), ok == "✅", int(count), 0, None, "backfilled from run-log.md")
            added += 1
    con.commit()
    return added


def _family(source: str) -> str:
    return "websearch" if source.startswith("websearch:") else source


def audit(con, today: dt.date | None = None, days: int = 7, config: dict | None = None,
          sweep_cfg: dict | None = None) -> str:
    today = today or dt.date.today()
    start = (today - dt.timedelta(days=days - 1)).isoformat()
    end = today.isoformat()
    config = config or run.load_config()
    sweep_cfg = sweep_cfg or sweep.load()
    runs = [dict(r) for r in con.execute(
        "SELECT * FROM source_runs WHERE run_date BETWEEN ? AND ? ORDER BY run_date, run_at", (start, end))]
    run_days = sorted({r["run_date"] for r in runs if not r["source"].startswith("websearch:")})

    # Keep the last run per source and day (re-runs on the same day replace earlier ones).
    last = {}
    for r in runs:
        last[(r["run_date"], r["source"])] = r
    by_source = defaultdict(list)
    for (day, src), r in sorted(last.items()):
        by_source[src].append(r)

    jobs = {r["key"]: dict(r) for r in con.execute("SELECT * FROM jobs")}
    obs_sources = defaultdict(set)
    for key, src in con.execute("SELECT job_key, source FROM observations"):
        obs_sources[key].add(_family(src))
    for key, src in con.execute("SELECT job_key, 'websearch' FROM sweep_hits WHERE job_key IS NOT NULL"):
        obs_sources[key].add(src)
    window_new = [j for j in jobs.values() if start <= j["first_seen_at"] <= end and not
                  (j["triage_reason"] or "").startswith("Duplicate of")]

    lines = [f"# Coverage audit · {start} → {end}", "",
             f"Generated {db.now()[:16]} from the registry database. Collection runs in the window: "
             f"{len(run_days)} ({', '.join(run_days) or 'none'}).", ""]

    # 1. Outcome
    tiers = defaultdict(int)
    for j in window_new:
        tiers[j["triage"]] += 1
    with_folder = sum(1 for j in window_new if j["application_file"])
    lines += ["## 1. What the search produced", "",
              f"- Roles first seen in the window: **{len(window_new)}** — " +
              ", ".join(f"{tiers[t]} {t}" for t in db.TRIAGE if tiers[t]) + (f"; {with_folder} have an application folder" if window_new else ""),
              f"- Roles tracked in total: {len(jobs)}", ""]

    # 2. Feed health
    configured = {sources.source_id(e): e["name"] for e in config.get("employers", [])}
    configured["ba"] = "Bundesagentur für Arbeit"
    feed_rows, flags = [], []
    for sid in sorted(set(configured) | {s for s in by_source if not s.startswith("websearch:")}):
        rs = by_source.get(sid, [])
        new_roles = sum(1 for j in window_new if j["first_seen_src"] == sid)
        only = sum(1 for k, srcs in obs_sources.items() if srcs == {sid} and jobs.get(k, {}).get("triage") != "excluded")
        fails = sum(1 for r in rs if not r["ok"])
        counts = [r["postings"] for r in rs if r["ok"]]
        nonzero = [r["run_date"] for r in rs if r["ok"] and r["postings"] > 0]
        flag = ""
        if not rs:
            flag = "never ran in window" if sid in configured else ""
        elif rs[-1]["ok"] == 0:
            flag = "FAILING (last run)"
        elif fails:
            flag = f"{fails} failed run(s)"
        elif counts and max(counts) == 0:
            flag = "zero postings all week"
        if sid not in configured:
            flag = (flag + "; " if flag else "") + "no longer configured"
        if flag:
            flags.append((sid, flag))
        avg = f"{statistics.mean(counts):.0f}" if counts else "—"
        feed_rows.append(f"| {sid} | {configured.get(sid, '')} | {len(rs)} | {avg} | {new_roles} | {only} | "
                         f"{nonzero[-1] if nonzero else '—'} | {flag} |")
    lines += ["## 2. Feed health", "",
              "*New roles* = registered from this source in the window. *Only here* = tracked, non-excluded roles that no other "
              "source ever reported (all time), i.e. what we would lose without this source.", "",
              "| Source | Employer | Runs | Avg postings | New roles | Only here | Last non-zero | Flag |",
              "|---|---|---|---|---|---|---|---|", *feed_rows, ""]

    # 3. Search sweep
    sweep_runs = {s: rs for s, rs in by_source.items() if s.startswith("websearch:")}
    hits = [dict(r) for r in con.execute("SELECT * FROM sweep_hits WHERE hit_date BETWEEN ? AND ?", (start, end))]
    per_query = defaultdict(lambda: {"runs": 0, "results": 0, "new": 0, "matched": 0, "excluded": 0})
    for s, rs in sweep_runs.items():
        q = s.split(":", 1)[1]
        per_query[q]["runs"] += len(rs)
        per_query[q]["results"] += sum(r["postings"] for r in rs)
    for h in hits:
        per_query[h["query_id"]][h["result"]] += 1
    only_sweep = sum(1 for k, srcs in obs_sources.items() if srcs == {"websearch"} and jobs.get(k, {}).get("triage") != "excluded")
    disc = [dict(r) for r in con.execute("SELECT * FROM discoveries WHERE substr(found_at,1,10) BETWEEN ? AND ?", (start, end))]
    all_ids = [q["id"] for q in sweep_cfg["queries"]]
    never = [q for q in all_ids if q not in per_query or per_query[q]["runs"] == 0]
    zero_yield = [q for q, v in per_query.items() if v["runs"] >= 2 and v["new"] == 0 and v["matched"] == 0]
    lines += ["## 3. Search sweep", "",
              f"- Queries run: {sum(v['runs'] for v in per_query.values())} (of {len(all_ids)} configured; "
              f"not run in the window: {len(never)})",
              f"- Hits recorded: {len(hits)} — {sum(1 for h in hits if h['result'] == 'new')} new, "
              f"{sum(1 for h in hits if h['result'] == 'matched')} already tracked, "
              f"{sum(1 for h in hits if h['result'] == 'excluded')} excluded",
              f"- Roles that only the sweep ever found (all time): **{only_sweep}**",
              f"- Job boards discovered: {len(disc)} — " +
              (", ".join(f"{d['employer'] or d['ident']} ({d['kind']}: {d['action']})" for d in disc) or "none"), ""]
    if per_query:
        lines += ["| Query | Runs | Results examined | New | Already tracked | Excluded |", "|---|---|---|---|---|---|"]
        for q, v in sorted(per_query.items(), key=lambda x: (-x[1]["new"], -x[1]["matched"], x[0])):
            lines.append(f"| {q} | {v['runs']} | {v['results']} | {v['new']} | {v['matched']} | {v['excluded']} |")
        lines.append("")

    # 4. Detection speed
    lags = []
    for j in window_new:
        if j["employer_posted_at"]:
            try:
                lags.append((dt.date.fromisoformat(j["first_seen_at"]) - dt.date.fromisoformat(j["employer_posted_at"])).days)
            except ValueError:
                pass
    lines += ["## 4. How fast new roles are found", ""]
    if lags:
        lines += [f"- Roles with an employer posting date: {len(lags)}; found the same or next day: "
                  f"{sum(1 for x in lags if x <= 1)}; median delay {statistics.median(lags):.0f} day(s); slowest {max(lags)} days.", ""]
    else:
        lines += ["- No new role in the window had an employer posting date.", ""]

    # 5. Actions
    actions = [f"- Check `{sid}`: {flag}." for sid, flag in flags if "FAILING" in flag or "failed" in flag]
    actions += [f"- `{sid}` returned zero postings all week; confirm the feed address still works." for sid, flag in flags
                if flag == "zero postings all week"]
    if zero_yield:
        actions.append("- Sweep queries with no hits on ≥ 2 runs; reword or replace: " + ", ".join(zero_yield))
    if only_sweep == 0 and sum(v["runs"] for v in per_query.values()) >= 20:
        actions.append("- The sweep has not found anything the feeds missed; consider fewer queries per day.")
    added = [d for d in disc if d["action"] == "added"]
    if added:
        actions.append(f"- {len(added)} new feed(s) added this week; check their first results in the next run-log.")
    lines += ["## 5. Suggested actions", "", *(actions or ["- Nothing urgent."]), ""]
    return "\n".join(lines)


def write(con, today: dt.date | None = None, days: int = 7, reports: Path = run.REPORTS) -> Path:
    today = today or dt.date.today()
    backfill_from_logs(con, reports)
    out = reports / today.isoformat() / "coverage-audit.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(audit(con, today, days), encoding="utf-8")
    return out
