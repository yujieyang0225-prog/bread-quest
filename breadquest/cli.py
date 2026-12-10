"""Command line for the job registry.

Usage (from the repo folder; the workspace is $BREADQUEST_HOME or ./workspace, see ws.py):
    python3 -m breadquest setup [--example munich-tech]   # create a workspace with templates
    python3 -m breadquest import-seed roles.json
    python3 -m breadquest observe KEY --status employer_live --source workday-cxs --url URL --evidence "..."
    python3 -m breadquest set KEY triage=shortlist user_action=applied
    python3 -m breadquest list [--triage shortlist] [--status employer_live]
    python3 -m breadquest export [--out output/jobs/registry.md]
    python3 -m breadquest run                 # daily collection -> output/reports/<date>/
    python3 -m breadquest merge DUP_KEY INTO_KEY   # fold a duplicate into the kept job
    python3 -m breadquest log-delivery --subject S --message-id ID [--verified] [--note N]

Applications (one folder per application under applications/, see apps.py):
    python3 -m breadquest app new --key KEY [--lang DE]          # from the registry
    python3 -m breadquest app new --employer E --title T [--job-id ID] [--url U]   # pasted JD
    python3 -m breadquest app diff FOLDER      # before/after table + keyword-stuffing guard
    python3 -m breadquest app build FOLDER     # "CV_<name>.pdf" + "Cover_Letter_<name>.pdf"
    python3 -m breadquest app check FOLDER     # quality gate before status 'ready'
    python3 -m breadquest app submit FOLDER [--date D]   # user says it was sent: freeze copies
    python3 -m breadquest app status FOLDER interview [--note N]
    python3 -m breadquest app verify [FOLDER]  # submitted copies unchanged?
    python3 -m breadquest app tracker          # rebuild applications/Application_Tracker.csv
    python3 -m breadquest app find "acme lab"      # locate an application folder
    python3 -m breadquest app list [--status applied]  # all application folders
    python3 -m breadquest find "acme robotics"        # locate a role in the registry

After sending (see interviews.py):
    python3 -m breadquest app log FOLDER follow-up|reply|info-request|interview-invite|interview-held|thank-you|rejection|offer [--date D] [--at "YYYY-MM-DD HH:MM"] [--note N]
    python3 -m breadquest app followups [--today D]    # follow-ups, thank-you notes and interviews due
    python3 -m breadquest stories check                # story bank: evidence IDs and numbers traceable
    python3 -m breadquest outcomes [--out FILE]        # interview rate by posting age, source and fit

Search sweep, feed discovery and coverage audit (see sweep.py, audit.py):
    python3 -m breadquest sweep plan                   # today's rotating web-search queries
    python3 -m breadquest sweep add --query-id ID --employer E --title T --url U [--employer-page] [--category internship]
    python3 -m breadquest sweep log --query-id ID --results N [--note N] [--error E]
    python3 -m breadquest sweep platforms               # LinkedIn/StepStone/Indeed/Xing search URLs
    python3 -m breadquest sweep add-batch --query-id platform-... [--file hits.json]   # list-page hits
    python3 -m breadquest feeds detect URL             # which job-board system is behind a link?
    python3 -m breadquest feeds add URL --name "Company" [--via websearch:ID]   # probe, then add to sources.toml
    python3 -m breadquest audit [--days 7]             # writes output/reports/<today>/coverage-audit.md

Getting started (evidence.py, cvaudit.py, explore.py, net.py):
    python3 -m breadquest evidence new|list|check|confirm|import   # evidence bank built in onboarding
    python3 -m breadquest cv audit OLD_CV.pdf          # numbered fix list → output/cv-audit/
    python3 -m breadquest explore stats                # recurring terms per direction vs your evidence
    python3 -m breadquest lanes show|add|remove        # the fields search screens for (config/lanes.json)
    python3 -m breadquest net add|log|list|followups   # networking and referral funnel
"""

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

from . import (apps, audit, cvaudit, dashboard, db, doclang, evidence, explore, interviews, mail, net, outcomes, rules,
               run as daily, setup, sweep, today, ws)
from . import doctor as doctor_mod, schedule as schedule_mod

ROOT = ws.HOME
DEFAULT_EXPORT = ws.output("jobs", "registry.md")

TRIAGE_ORDER = {t: i for i, t in enumerate(db.TRIAGE)}
STATUS_ORDER = {s: i for i, s in enumerate(db.STATUSES)}
STATUS_LABEL = {
    "employer_live": "🟢 live (employer)",
    "employer_page_only": "🟡 employer page",
    "third_party_only": "🟠 board only",
    "unknown": "⚪ unknown",
    "removed": "🔴 removed",
    "closed": "⛔ closed",
}


def import_seed(con, path: Path) -> int:
    roles = json.loads(path.read_text())
    for role in roles:
        role = dict(role)
        key = role.pop("key")
        checks = role.pop("observations", [])
        db.upsert_job(con, key, **role)
        for obs in checks:
            db.observe(con, key, **obs)
    con.commit()
    return len(roles)


def _sorted(rows):
    return sorted(rows, key=lambda r: (TRIAGE_ORDER[r["triage"]], STATUS_ORDER[r["status"]],
                                       -(r["fit_score"] or 0), r["employer"], r["title"]))


def _link(r) -> str:
    url = r["apply_url"] or r["official_url"]
    return f"[link]({url})" if url else "—"


def _row(r) -> str:
    title = r["title"] + (f" ({r['req_id']})" if r["req_id"] else "")
    dates = []
    if r["employer_posted_at"]:
        dates.append(f"posted {r['employer_posted_at']}")
    elif r["board_posted_at"]:
        dates.append(f"board {r['board_posted_at']}")
    if r["deadline"]:
        dates.append(f"**deadline {r['deadline']}**")
    action = "" if r["user_action"] == "none" else f" · *{r['user_action']}*"
    app = f" · `{r['application_file']}`" if r["application_file"] else ""
    cells = [
        r["triage"], f"{r['fit_score']}" if r["fit_score"] else "—",
        f"**{r['employer']}** · {title}", f"{r['city'] or '?'} ({r['area'] or '?'})",
        r["weekly_hours"] or "?", STATUS_LABEL[r["status"]] + f" {(r['status_checked_at'] or '')[:10]}",
        ", ".join(dates) or "—", _link(r), (r["fit_notes"] or "") + action + app,
    ]
    return "| " + " | ".join(c.replace("|", "/") for c in cells) + " |"


HEADER = ("| Triage | Fit | Role | Where | Hours | Status (checked) | Dates | Apply | Notes |\n"
          "|---|---|---|---|---|---|---|---|---|")


def export(con, out: Path) -> None:
    rows = [dict(r) for r in con.execute("SELECT * FROM jobs")]
    active = [r for r in rows if r["triage"] != "excluded"]
    student = _sorted([r for r in active if r["category"] in ("working_student", "research_assistant", "ambiguous")])
    intern = _sorted([r for r in active if r["category"] in ("internship", "thesis")])
    excluded = sorted([r for r in rows if r["triage"] == "excluded"], key=lambda r: (r["employer"], r["title"]))
    counts = {s: sum(r["status"] == s for r in rows) for s in db.STATUSES}
    lines = [
        "# Job registry",
        "",
        f"Generated from `{apps.rel(db.DEFAULT_DB)}` on {db.now()[:16]}. Do not edit by hand; "
        "run `python3 -m breadquest export` after changes.",
        "",
        f"Search area: {daily.load_config()['search'].get('area_label', 'see config/sources.toml')}. "
        f"Role types: {', '.join(ws.SEARCH.get('categories', ['working_student', 'internship', 'research_assistant']))}. "
        "Discovery keeps every role with fit ≥ 30 (shortlist ≥ 70, candidate 50–69, stretch 30–49). "
        "Excluded: roles outside the area or the chosen role types and lanes. "
        f"Applications: `{apps.rel(apps.TRACKER)}`.",
        "",
        f"{len(rows)} roles tracked: " + ", ".join(f"{counts[s]} {STATUS_LABEL[s]}" for s in db.STATUSES if counts[s]) + ".",
        "",
        "Dates: `posted` is the employer's own date; `board` is a job-board date and may be a repost. "
        "Fit scores were set by hand (duties 35 %, skills 35 %, domain 15 %, logistics 15 %) and only rank fit.",
        "",
        "## A. Working student / student assistant",
        "", HEADER, *map(_row, student), "",
        "## B. Internships and theses",
        "", HEADER, *map(_row, intern), "",
        "## C. Excluded",
        "",
        "| Role | Where | Status | Reason |",
        "|---|---|---|---|",
        *[f"| **{r['employer']}** · {r['title']} | {r['city'] or '?'} | {STATUS_LABEL[r['status']]} | {r['triage_reason'] or ''} |"
          for r in excluded],
        "",
        "## Status legend",
        "",
        *[f"- {STATUS_LABEL[s]}: {d}" for s, d in db.STATUSES.items()],
        "",
    ]
    out.write_text("\n".join(lines))


def start_command(a) -> int:
    if a.cmd == "evidence":
        if a.ev_cmd == "new":
            print(f"created {apps.rel(evidence.new(a.title, a.type, a.org, a.role, a.dates, a.source))}")
        elif a.ev_cmd == "list":
            print(evidence.table(evidence.load()))
        elif a.ev_cmd == "check":
            results = evidence.check()
            for ok, msg in results:
                print(("PASS " if ok else "OPEN ") + msg)
            return 0 if all(ok for ok, _ in results) else 1
        elif a.ev_cmd == "confirm":
            for i in a.ids:
                print(f"confirmed {apps.rel(evidence.confirm(i))}")
        elif a.ev_cmd == "import":
            raw, drafts = evidence.import_file(a.file)
            print(f"wrote {apps.rel(raw)}" + (f"; {len(drafts)} unconfirmed draft entries" if drafts else ""))
    elif a.cmd == "cv" and a.cv_cmd != "audit":
        import subprocess
        here = ws.CODE / "cv"
        if a.cv_cmd == "general":
            for extra in ([], ["--one-page"]):
                subprocess.run([sys.executable, str(here / "latex_cv.py"), *extra], check=True)
        elif a.cv_cmd == "variant":
            from .cv import variant
            variant.main([str(a.spec)] + (["--out-dir", str(a.out_dir)] if a.out_dir else []))
        else:
            from .cv import long_cv
            long_cv.main((["--source", str(a.source)] if a.source else []) + (["--pdf", str(a.pdf)] if a.pdf else []))
    elif a.cmd == "cv":
        findings = cvaudit.audit(a.file)
        out = cvaudit.report(a.file, findings)
        for i, f in enumerate(findings, 1):
            print(f"{i:>2}. [{f['area']}] {f['finding']} → {f['fix']}")
        print(f"wrote {apps.rel(out)}")
    elif a.cmd == "explore":
        result = explore.stats(min_share=a.min_share)
        if not result:
            print(f"no job ads yet: save ~20 per direction as .md/.txt in {apps.rel(explore.DIR)}/<direction>/")
            return 1
        report, learn = explore.report(result)
        print(f"wrote {apps.rel(report)} and {apps.rel(learn)}")
    elif a.cmd == "lanes":
        if a.lanes_cmd == "show":
            print(json.dumps(explore.lanes_load(), ensure_ascii=False, indent=1))
        elif a.lanes_cmd == "add":
            split = lambda v: [w for w in v.split(",") if w.strip()]
            explore.lanes_add(a.name, split(a.keywords), split(a.strong), split(a.exclude))
            print(f"lane {a.name} saved in {apps.rel(explore.lanes_path())}")
        else:
            explore.lanes_remove(a.name)
            print(f"lane {a.name} removed")
    return 0


def net_command(con, a) -> int:
    if a.net_cmd == "add":
        print(f"contact {net.add(con, a.name, a.company, a.channel, a.role, a.note, a.date, a.stage)} added")
    elif a.net_cmd == "log":
        app = None
        if a.app:
            f = a.app if a.app.is_absolute() else ROOT / a.app
            app = apps.rel(f)
        c = net.log(con, a.id, a.stage, a.date, a.note, app)
        print(f"{c['name']} · {c['company']}: {c['stage']} (furthest {c['furthest']})")
    elif a.net_cmd == "list":
        net.expire(con)
        rows = [r for r in net.all_contacts(con) if not a.stage or r["stage"] == a.stage]
        print(net.table(rows) if rows else "no contacts yet")
    elif a.net_cmd == "followups":
        day = dt.date.fromisoformat(a.today) if a.today else None
        net.expire(con, day)
        for f in net.followups(con, day):
            print(f"#{f['id']} {f['name']} · {f['company']} ({f['stage']}, {f['idle']} days): {f['what']}")
    dashboard.build(con)
    return 0


def app_command(con, a) -> int:
    rc = _app_command(con, a)
    if a.app_cmd in ("submit", "status", "log", "new"):
        dashboard.build(con)          # keep the local dashboard in step with every status change
    return rc


def _app_command(con, a) -> int:
    folder = getattr(a, "folder", None)
    if folder is not None:
        # accept a path as printed (relative to the workspace) or as typed from the current folder
        folder = folder if folder.is_absolute() else (folder.resolve() if folder.exists() else ROOT / folder)
    if a.app_cmd == "new":
        f = apps.new(con, a.key, a.employer, a.title, a.job_id, a.url, a.category, a.lang, fork=a.fork)
        apps.write_tracker()
        print(f"created {apps.rel(f)}/")
    elif a.app_cmd == "diff":
        table, warnings = apps.diff(folder)
        print(table)
        for w in warnings:
            print("WARNING:", w)
        return 1 if warnings else 0
    elif a.app_cmd == "build":
        for w in apps.build(folder):
            print("WARNING:", w)
        print(f"built {apps.rel(folder)}/{apps.UPLOAD_CV}")
    elif a.app_cmd == "check":
        results = apps.check(folder)
        for ok, msg in results:
            print(("PASS " if ok else "FAIL ") + msg)
        for w in apps.polish_warnings(folder):
            print("WARN " + w)
        return 0 if all(ok for ok, _ in results) else 1
    elif a.app_cmd == "submit":
        snap = apps.submit(con, folder, a.date, a.note)
        print(f"froze {apps.rel(snap)}/ and set status applied")
    elif a.app_cmd == "status":
        apps.set_status(con, folder, a.status, a.note, a.date)
        print(f"{apps.rel(folder)}: {a.status}")
    elif a.app_cmd == "verify":
        problems = []
        for f in ([folder] if folder else apps.all_folders()):
            problems += apps.verify(f)
        print("\n".join(problems) or "all submitted copies unchanged")
        return 1 if problems else 0
    elif a.app_cmd in ("find", "list"):
        hits = (apps.find(a.query) if a.app_cmd == "find" else
                [(f, apps.read_record(f)[0]) for f in apps.all_folders()])
        if a.app_cmd == "list" and a.status:
            hits = [(f, m) for f, m in hits if m.get("status") == a.status]
        for f, m in hits:
            print(f"{m.get('status', ''):<9} {str(m.get('match_score', '')):>3}  {m.get('submitted') or '':<10}  "
                  f"{m.get('company', '')} · {m.get('position', '')}  →  {apps.rel(f)}")
        if not hits:
            print("no matching application folder")
        return 0 if hits else 1
    elif a.app_cmd == "tracker":
        print(f"wrote {apps.rel(apps.write_tracker())}")
    elif a.app_cmd == "log":
        status = interviews.log_event(con, folder, a.event, a.note, a.date, a.at)
        print(f"{apps.rel(folder)}: logged {a.event}; status {status}")
    elif a.app_cmd == "dashboard":
        print(f"wrote {apps.rel(dashboard.build(con, open_it=a.open, lang=a.lang))}")
    elif a.app_cmd == "followups":
        day = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
        items = interviews.followups(day)
        for i in items:
            print(f"{'!' if i['urgent'] else ' '} {i['status']:<9} {i['when'] or '':<16} {i['company']} · {i['position']}"
                  f"  →  {i['action']}" + (f"  [sent {i['submitted']}, {i.get('followups_sent', 0)} follow-up(s)]"
                                         if i['status'] == 'applied' and i['submitted'] else ""))
        if not items:
            print("no sent applications waiting")
    return 0


def mail_command(con, a) -> int:
    if a.mail_cmd == "import":
        msgs = mail.import_export(a.file, a.since, a.all)
        out = mail.MAIL_DIR / dt.date.today().isoformat() / "dump.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(msgs, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(msgs)} messages → {apps.rel(out)}; next: mail pending {apps.rel(out)}")
        return 0
    msgs = mail.load(a.file)
    if a.mail_cmd == "pending":
        new = mail.pending(con, msgs)
        out = a.file.with_name("pending.json")
        out.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(new)} of {len(msgs)} messages are new → {out}")
        return 0
    rows = mail.plan(con, msgs)
    done = mail.apply(con, rows, set(a.accept)) if a.apply else []
    text = mail.report(rows, a.apply)
    out = a.file.with_name("sync_report.md")
    out.write_text(text, encoding="utf-8")
    print(text)
    for d in done:
        print(d)
    print(f"wrote {out}")
    if a.apply:
        print(f"rebuilt {apps.rel(dashboard.build(con))}")
    return 0


TOOL_HINTS = {
    "pdftotext": "poppler", "pdfinfo": "poppler", "pdffonts": "poppler", "pdfimages": "poppler",
    "tectonic": "tectonic", "xattr": None, "open": None,
}


def main(argv=None) -> int:
    """Entry point: run the command; turn a missing external tool into one line that says what to install."""
    try:
        return _main(argv)
    except FileNotFoundError as e:
        name = Path(str(e.filename or "")).name
        if name in TOOL_HINTS:
            pkg = TOOL_HINTS[name]
            hint = (f"install {pkg}: macOS `brew install {pkg}`, Ubuntu `sudo apt install "
                    f"{'poppler-utils' if pkg == 'poppler' else pkg}`, Windows: see docs/platforms.md"
                    if pkg else "this step only works on macOS")
            print(f"Missing tool: {name} ({hint}). Run `python3 -m breadquest doctor` to check everything at once.",
                  file=sys.stderr)
            return 2
        raise


def _main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="breadquest")
    p.add_argument("--db", type=Path, default=db.DEFAULT_DB)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup", help="create the workspace folder with templates")
    s.add_argument("--example", help=f"copy an example search config: {', '.join(setup.examples())}")
    sub.add_parser("doctor", help="health check: Python, PDF tools, profile, search area, CV, evidence, schedule")
    x = sub.add_parser("daily", help="the morning run without AI: feeds, today's table, follow-ups, dashboard, digest")
    x.add_argument("--agent", choices=sorted(schedule_mod.AGENTS), help="then let this agent do sweep + triage unattended")
    x.add_argument("--no-fetch", action="store_true", help="skip fetching feeds (digest only)")
    x = sub.add_parser("schedule", help="run `daily` every morning (LaunchAgent / cron / Task Scheduler)")
    ssub = x.add_subparsers(dest="sched_cmd", required=True)
    y = ssub.add_parser("install"); y.add_argument("--time", default="07:30", help="HH:MM, local time")
    y.add_argument("--agent", choices=sorted(schedule_mod.AGENTS)); y.add_argument("--dry-run", action="store_true")
    ssub.add_parser("remove"); ssub.add_parser("status")
    ssub.add_parser("prompt", help="print the unattended agent prompt (for a scheduled task in the Claude app)")
    s = sub.add_parser("evidence", help="evidence bank: every claim cites an ID from here")
    esub = s.add_subparsers(dest="ev_cmd", required=True)
    x = esub.add_parser("new"); x.add_argument("--title", required=True); x.add_argument("--type", default="work",
        choices=evidence.TYPES); x.add_argument("--org", default=""); x.add_argument("--role", default="")
    x.add_argument("--dates", default=""); x.add_argument("--source", default="")
    esub.add_parser("list"); esub.add_parser("check")
    esub.add_parser("confirm").add_argument("ids", nargs="+")
    esub.add_parser("import").add_argument("file", type=Path)
    s = sub.add_parser("cv", help="CV tools"); csub = s.add_subparsers(dest="cv_cmd", required=True)
    csub.add_parser("audit").add_argument("file", type=Path)
    x = csub.add_parser("general", help="general CV from the master: full + one page (output/cv/)")
    x = csub.add_parser("variant", help="one-page CV for a direction, from a spec (see breadquest/cv/variant.py)")
    x.add_argument("spec", type=Path); x.add_argument("--out-dir", type=Path)
    x = csub.add_parser("long", help="long CV with every entry, from resume/master-long.md or the master")
    x.add_argument("--source", type=Path); x.add_argument("--pdf", type=Path)
    s = sub.add_parser("explore", help="which directions fit: job-ad terms vs your evidence")
    s.add_argument("explore_cmd", choices=("stats",)); s.add_argument("--min-share", type=float, default=0.25)
    s = sub.add_parser("lanes", help="fields the search screens for (config/lanes.json)")
    lsub = s.add_subparsers(dest="lanes_cmd", required=True)
    lsub.add_parser("show")
    x = lsub.add_parser("add"); x.add_argument("name"); x.add_argument("--keywords", required=True)
    x.add_argument("--strong", default=""); x.add_argument("--exclude", default="")
    lsub.add_parser("remove").add_argument("name")
    s = sub.add_parser("net", help="networking and referrals"); nsub = s.add_subparsers(dest="net_cmd", required=True)
    x = nsub.add_parser("add"); x.add_argument("--name", required=True); x.add_argument("--company", required=True)
    x.add_argument("--channel", default="linkedin", choices=net.CHANNELS); x.add_argument("--role", default="")
    x.add_argument("--note", default=""); x.add_argument("--date"); x.add_argument("--stage", default="request",
        choices=net.STAGES)
    x = nsub.add_parser("log"); x.add_argument("id", type=int); x.add_argument("stage", choices=net.STAGES + net.ENDS)
    x.add_argument("--date"); x.add_argument("--note", default=""); x.add_argument("--app", type=Path)
    x = nsub.add_parser("list"); x.add_argument("--stage")
    nsub.add_parser("followups").add_argument("--today")
    s = sub.add_parser("import-seed"); s.add_argument("file", type=Path)
    s = sub.add_parser("observe")
    s.add_argument("key"); s.add_argument("--status", required=True, choices=db.STATUSES)
    s.add_argument("--source", required=True); s.add_argument("--url"); s.add_argument("--evidence")
    s.add_argument("--http", type=int)
    x = sub.add_parser("lang", help="recommend German or English documents for a role (the document fork)")
    x.add_argument("--file", type=Path, required=True, help="the job ad as text (or a Job_Description.md)")
    x.add_argument("--key", help="save the recommendation on this registry role (doc_lang)")
    s = sub.add_parser("set"); s.add_argument("key"); s.add_argument("pairs", nargs="+", metavar="field=value")
    s = sub.add_parser("list"); s.add_argument("--triage", choices=db.TRIAGE); s.add_argument("--status", choices=db.STATUSES)
    s.add_argument("--first-seen", help="only roles first seen on this date (YYYY-MM-DD)")
    s = sub.add_parser("sweep", help="daily web-search sweep")
    ssub = s.add_subparsers(dest="sweep_cmd", required=True)
    x = ssub.add_parser("plan"); x.add_argument("--n", type=int); x.add_argument("--date")
    x = ssub.add_parser("add")
    for opt in ("--query-id", "--employer", "--title", "--url"):
        x.add_argument(opt, required=True)
    x.add_argument("--city"); x.add_argument("--req-id"); x.add_argument("--posted")
    x.add_argument("--category", choices=("working_student", "research_assistant", "internship"))
    x.add_argument("--employer-page", action="store_true", help="the hit was verified open on the employer's own page")
    x = ssub.add_parser("platforms", help="today's job-platform search URLs for the built-in browser")
    x = ssub.add_parser("add-batch", help="record list-page hits: JSON array or JSON lines on stdin or --file")
    x.add_argument("--query-id", required=True); x.add_argument("--file", type=Path)
    x = ssub.add_parser("log"); x.add_argument("--query-id", required=True); x.add_argument("--results", type=int, required=True)
    x.add_argument("--error", help="the search itself failed")
    x.add_argument("--note", help="anything worth recording (stale hits, closed roles, ...)")
    s = sub.add_parser("feeds", help="detect and add employer job-board feeds")
    fsub = s.add_subparsers(dest="feeds_cmd", required=True)
    fsub.add_parser("detect").add_argument("url")
    x = fsub.add_parser("probe"); x.add_argument("url"); x.add_argument("--name", default="?")
    x = fsub.add_parser("add"); x.add_argument("url"); x.add_argument("--name", required=True); x.add_argument("--via")
    s = sub.add_parser("audit", help="coverage audit"); s.add_argument("--days", type=int, default=7)
    s = sub.add_parser("outcomes", help="interview rate by posting age, discovery source and fit")
    s.add_argument("--out", type=Path)
    s = sub.add_parser("find", help="search the registry by key, employer, title, job id or URL"); s.add_argument("query")
    s = sub.add_parser("export"); s.add_argument("--out", type=Path, default=DEFAULT_EXPORT)
    sub.add_parser("run")
    s = sub.add_parser("merge"); s.add_argument("dup"); s.add_argument("into")
    s = sub.add_parser("app", help="per-application folders, change logs and submitted snapshots")
    asub = s.add_subparsers(dest="app_cmd", required=True)
    x = asub.add_parser("new")
    x.add_argument("--key"); x.add_argument("--employer"); x.add_argument("--title"); x.add_argument("--job-id")
    x.add_argument("--url"); x.add_argument("--category", default="working_student", choices=db.CATEGORIES)
    x.add_argument("--lang", choices=("EN", "DE"), help="letter language; default from the fork")
    x.add_argument("--fork", choices=("DE", "MIXED", "EN"), help="document fork; default the role's doc_lang, else EN")
    for name in ("diff", "build", "check"):
        asub.add_parser(name).add_argument("folder", type=Path)
    x = asub.add_parser("submit"); x.add_argument("folder", type=Path); x.add_argument("--date"); x.add_argument("--note", default="")
    x = asub.add_parser("status"); x.add_argument("folder", type=Path); x.add_argument("status", choices=apps.STATUSES)
    x.add_argument("--note", default=""); x.add_argument("--date")
    asub.add_parser("verify").add_argument("folder", type=Path, nargs="?")
    asub.add_parser("tracker")
    asub.add_parser("find").add_argument("query")
    x = asub.add_parser("list"); x.add_argument("--status", choices=apps.STATUSES)
    x = asub.add_parser("log", help="record a follow-up, reply, interview, rejection or offer")
    x.add_argument("folder", type=Path); x.add_argument("event", choices=sorted(interviews.EVENTS))
    x.add_argument("--note", default=""); x.add_argument("--date", help="day it happened (default today)")
    x.add_argument("--at", help="interview date and time, 'YYYY-MM-DD HH:MM'")
    asub.add_parser("followups").add_argument("--today")
    x = asub.add_parser("dashboard", help="local HTML dashboard → output/dashboard/"); x.add_argument("--open", action="store_true")
    x.add_argument("--lang", help="en (default, or profile [ui] language) or zh")
    s = sub.add_parser("mail", help="employer emails -> application status (dry run unless --apply)")
    msub = s.add_subparsers(dest="mail_cmd", required=True)
    x = msub.add_parser("pending", help="keep only messages never processed"); x.add_argument("file", type=Path)
    x = msub.add_parser("import", help="mail export (.mbox / .eml / folder of .eml) -> dump.json, no connector needed")
    x.add_argument("file", type=Path); x.add_argument("--since", help="YYYY-MM-DD"); x.add_argument("--all", action="store_true")
    x = msub.add_parser("sync"); x.add_argument("file", type=Path); x.add_argument("--apply", action="store_true")
    x.add_argument("--accept", nargs="*", default=[], help="msg ids of weak matches to apply anyway")
    s = sub.add_parser("today", help="morning shortlist: list open roles, then pick which get folders")
    tsub = s.add_subparsers(dest="today_cmd", required=True)
    x = tsub.add_parser("list"); x.add_argument("--max", type=int, default=15); x.add_argument("--date")
    x = tsub.add_parser("pick"); x.add_argument("numbers", help="e.g. 1,3,5 or 2-4"); x.add_argument("--date")
    s = sub.add_parser("stories", help="interview story bank")
    s.add_argument("stories_cmd", choices=("check",))
    s = sub.add_parser("log-delivery")
    s.add_argument("--to", default=ws.EMAIL); s.add_argument("--subject", required=True)
    s.add_argument("--message-id"); s.add_argument("--verified", action="store_true"); s.add_argument("--note")
    a = p.parse_args(argv)
    if a.cmd == "setup":
        made = setup.run(ws.HOME, a.example)
        print(f"workspace: {ws.HOME}")
        print("\n".join(f"  + {m}" for m in made) if made else "  nothing to add; everything exists")
        print("next: fill in profile.toml [candidate], then tell your AI assistant \"onboard me\" (see AGENTS.md)")
        return 0
    if a.cmd in ("evidence", "cv", "explore", "lanes"):
        return start_command(a)
    con = db.connect(a.db)
    if a.cmd == "net":
        return net_command(con, a)

    if a.cmd == "import-seed":
        print(f"imported {import_seed(con, a.file)} roles")
    elif a.cmd == "observe":
        db.observe(con, a.key, a.status, a.source, a.url, a.evidence, a.http)
        con.commit()
    elif a.cmd == "lang":
        rec = doclang.recommend(a.file.read_text(encoding="utf-8"))
        print(doclang.summary(rec))
        if a.key:
            db.upsert_job(con, a.key, doc_lang=rec["fork"], doc_lang_why="; ".join(rec["reasons"] + rec["notes"])[:400])
            con.commit()
            print(f"saved doc_lang={rec['fork']} on {a.key} (override: set {a.key} doc_lang=EN|MIXED|DE)")
    elif a.cmd == "set":
        fields = dict(pair.split("=", 1) for pair in a.pairs)
        if "fit_score" in fields:
            fields["fit_score"] = int(fields["fit_score"])
        db.upsert_job(con, a.key, **fields)
        con.commit()
    elif a.cmd == "list":
        q, args = "SELECT * FROM jobs WHERE 1=1", []
        if a.triage:
            q += " AND triage = ?"; args.append(a.triage)
        if a.status:
            q += " AND status = ?"; args.append(a.status)
        if a.first_seen:
            q += " AND first_seen_at = ?"; args.append(a.first_seen)
        for r in _sorted([dict(r) for r in con.execute(q, args)]):
            print(f"{r['triage']:<9} {r['status']:<18} {r['fit_score'] or '':>3}  {r['key']:<45} {r['employer']} · {r['title']}")
    elif a.cmd == "find":
        words = [w for w in rules.fold(a.query).split() if w]
        rows = [dict(r) for r in con.execute("SELECT * FROM jobs")]
        hits = [r for r in rows if all(w in rules.fold(" ".join(str(r[k] or "") for k in
                ("key", "employer", "title", "req_id", "official_url", "apply_url", "source_url"))) for w in words)]
        for r in _sorted(hits):
            print(f"{r['triage']:<9} {r['status']:<18} {r['fit_score'] or '':>3}  {r['key']:<40} {r['employer']} · {r['title']}"
                  + (f"  [{r['user_action']}: {r['application_file']}]" if r["application_file"] else ""))
        if not hits:
            print("not in the registry")
        return 0 if hits else 1
    elif a.cmd == "export":
        export(con, a.out)
        print(f"wrote {a.out}")
    elif a.cmd == "run":
        out, day_dir = daily.run(con)
        export(con, DEFAULT_EXPORT)
        bad = [c["source"] for c in out["coverage"] if not c["ok"]]
        print(f"new fresh/recent {len(out['new'])}, undated {len(out['new_undated'])}, older {len(out['new_older'])}; "
              f"removed {len(out['removed'])}; failed sources: {', '.join(bad) or 'none'}")
        print(f"wrote {day_dir / 'candidates.json'} and {day_dir / 'run-log.md'}")
    elif a.cmd == "doctor":
        rows = doctor_mod.checks()
        print(doctor_mod.report(rows))
        return 1 if any(lvl == doctor_mod.FAIL for lvl, _, _ in rows) else 0
    elif a.cmd == "daily":
        path = schedule_mod.morning(con, fetch_feeds=not a.no_fetch)
        print(f"wrote {apps.rel(path)}")
        if a.agent:
            import subprocess
            r = subprocess.run(schedule_mod.agent_command(a.agent), cwd=schedule_mod.repo())
            return r.returncode
    elif a.cmd == "schedule":
        if a.sched_cmd == "install":
            print(schedule_mod.install(a.time, a.agent, a.dry_run))
        elif a.sched_cmd == "remove":
            print(schedule_mod.remove())
        elif a.sched_cmd == "status":
            print(schedule_mod.status() or "no daily run installed")
        else:
            print(schedule_mod.AGENT_PROMPT.format(repo=schedule_mod.repo(), day="<today>"))
    elif a.cmd == "merge":
        db.merge(con, a.dup, a.into)
        con.commit()
    elif a.cmd == "app":
        return app_command(con, a)
    elif a.cmd == "sweep":
        if a.sweep_cmd == "plan":
            day = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
            for q in sweep.plan(sweep.load(), day, a.n):
                doms = f"  allowed_domains={json.dumps(q['domains'])}" if q.get("domains") else ""
                print(f"{q['id']:<26} {q['query']}{doms}")
        elif a.sweep_cmd == "add":
            r = sweep.add_hit(con, dt.date.today(), a.query_id, a.employer, a.title, a.url, a.city, a.req_id,
                              a.category, a.employer_page, a.posted)
            print(f"{r['result']}: {r['key'] or ''} {r['reason']}".rstrip())
        elif a.sweep_cmd == "platforms":
            for q in sweep.platforms():
                print(f"{q['id']:<28} {q['url']}")
        elif a.sweep_cmd == "add-batch":
            text = a.file.read_text(encoding="utf-8") if a.file else sys.stdin.read()
            text = text.strip()
            hits = json.loads(text) if text.startswith("[") else [json.loads(l) for l in text.splitlines() if l.strip()]
            from collections import Counter
            res = sweep.add_batch(con, dt.date.today(), a.query_id, hits)
            for r in res:
                print(f"{r['result']:<9} {r['key'] or '':<40} {r['title']}  {r['reason'] or ''}".rstrip())
            print("summary:", dict(Counter(r["result"] for r in res)))
        elif a.sweep_cmd == "log":
            r = sweep.log_query(con, dt.date.today(), a.query_id, a.results, a.error, note=a.note)
            print(f"logged {r['query']}: {r['results']} results, {r['new']} new, {r['matched']} already tracked")
    elif a.cmd == "feeds":
        if a.feeds_cmd == "detect":
            cfg = sweep.detect(a.url)
            if not cfg:
                print("not a supported job-board system")
                return 1
            config = daily.load_config()
            print(f"{cfg['kind']}: {cfg['_ident']} → " + ("already tracked" if sweep.tracked(cfg, config) else "NOT tracked yet"))
        elif a.feeds_cmd == "probe":
            cfg = sweep.detect(a.url, a.name)
            if not cfg:
                print("not a supported job-board system")
                return 1
            r = sweep.probe(cfg, daily.load_config())
            print(f"ok={r['ok']} postings={r['count']} matching_roles={len(r['student_roles'])} {r['error'] or ''}")
            for t in r["student_roles"][:15]:
                print("  -", t)
        elif a.feeds_cmd == "add":
            r = sweep.add_feed(con, a.url, a.name, a.via)
            print(f"{r['action']}: {r['detail']}")
            for t in r.get("student_roles", []):
                print("  -", t)
            return 0 if r["action"] in ("added", "already_tracked") else 1
    elif a.cmd == "audit":
        out = audit.write(con, dt.date.today(), a.days)
        print(f"wrote {out}")
    elif a.cmd == "outcomes":
        text = outcomes.report(con)
        if a.out:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            a.out.write_text(text, encoding="utf-8")
            print(f"wrote {a.out}")
        else:
            print(text, end="")
    elif a.cmd == "today":
        day = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
        if a.today_cmd == "list":
            rows, passed, out = today.shortlist(con, day, a.max)
            if passed:
                print(f"{len(passed)} role(s) shown {today.PICK_DAYS}+ days ago and not picked → passed")
            print(today.table(rows) if rows else "no open roles waiting; run the search first")
            print(f"wrote {apps.rel(out)}")
        else:
            path = ws.output("reports", day.isoformat(), "shortlist.json")
            for r in today.pick(path, a.numbers):
                print(f"python3 -m breadquest app new --key {r['key']}    # {r['employer']} · {r['title']}")
    elif a.cmd == "mail":
        return mail_command(con, a)
    elif a.cmd == "stories":
        results = interviews.check_stories()
        for ok, msg in results:
            print(("PASS " if ok else "FAIL ") + msg)
        return 0 if all(ok for ok, _ in results) else 1
    elif a.cmd == "log-delivery":
        db.log_delivery(con, a.to, a.subject, a.message_id, a.verified, a.note)
        con.commit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
