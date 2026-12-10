import datetime as dt
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from breadquest import audit, db, run, sources, sweep

TODAY = dt.date(2026, 10, 26)
CFG = {"search": {"radius_km": 40, "home": [48.137, 11.575], "munich_names": ["München", "Munich"], "sbahn_towns": ["Garching"],
                  "fresh_days": 2, "recent_days": 7},
       "employers": [{"name": "Agile Robots", "kind": "greenhouse", "board": "agilerobotsse", "complete": True},
                     {"name": "NVIDIA", "kind": "workday", "complete": False,
                      "url": "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs",
                      "site": "https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite"}]}


class SweepTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.con = db.connect(self.tmp / "jobs.db")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_plan_rotates_and_mixes_groups(self):
        cfg = {"per_day": 3, "queries": [{"id": f"{g}{i}", "group": g, "query": "x"} for g in "abc" for i in range(3)]}
        days = [sweep.plan(cfg, TODAY + dt.timedelta(days=d)) for d in range(3)]
        self.assertEqual({q["group"] for q in days[0]}, {"a", "b", "c"})
        self.assertEqual(len({q["id"] for day in days for q in day}), 9)    # whole list within 3 days

    def test_detect_job_board_systems(self):
        cases = {
            "https://jobs.ashbyhq.com/applied/0101ab30": ("ashby", "applied"),
            "https://job-boards.eu.greenhouse.io/agilerobotsse/jobs/1": ("greenhouse", "agilerobotsse"),
            "https://jobs.eu.lever.co/acme/abc": ("lever", "acme"),
            "https://fortiss.jobs.personio.de/job/1": ("personio", "fortiss"),
            "https://jobs.smartrecruiters.com/Brainlab/7440": ("smartrecruiters", "Brainlab"),
            "https://intel.wd1.myworkdayjobs.com/en-US/External/job/Munich/x": ("workday", "intel/External"),
        }
        for url, (kind, ident) in cases.items():
            cfg = sweep.detect(url, "X")
            self.assertEqual((cfg["kind"], cfg["_ident"]), (kind, ident), url)
        self.assertEqual(sweep.detect("https://jobs.eu.lever.co/acme/abc")["region"], "eu")
        self.assertIsNone(sweep.detect("https://www.linkedin.com/jobs/view/123"))

    def test_tracked_compares_workday_by_url(self):
        self.assertTrue(sweep.tracked(sweep.detect("https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite/job/a"), CFG))
        self.assertTrue(sweep.tracked(sweep.detect("https://boards.greenhouse.io/agilerobotsse"), CFG))
        self.assertFalse(sweep.tracked(sweep.detect("https://jobs.ashbyhq.com/newco"), CFG))

    def test_add_feed_probes_then_appends_valid_toml(self):
        conf = self.tmp / "sources.toml"
        conf.write_text('[search]\nradius_km = 40\nmunich_names = ["München", "Munich"]\nsbahn_towns = []\n'
                        'fresh_days = 2\nrecent_days = 7\n\n[[employers]]\nname = "Agile Robots"\nkind = "greenhouse"\n'
                        'board = "agilerobotsse"\ncomplete = true\n', encoding="utf-8")
        body = json.dumps({"jobs": [{"id": "1", "title": "Working Student Robotics", "location": "Munich",
                                     "jobUrl": "u", "publishedAt": "2026-10-25T10:00:00Z"}]})
        fetch = lambda url, **kw: (200, body)
        r = sweep.add_feed(self.con, "https://jobs.ashbyhq.com/newco/123", "NewCo", "websearch:ats-ashby-ws", conf, fetch)
        self.assertEqual(r["action"], "added")
        cfg = run.load_config(conf)
        self.assertEqual(cfg["employers"][-1]["board"], "newco")
        self.assertEqual(cfg["employers"][-1]["added_via"], "websearch:ats-ashby-ws")
        again = sweep.add_feed(self.con, "https://jobs.ashbyhq.com/newco/456", "NewCo", None, conf, fetch)
        self.assertEqual(again["action"], "already_tracked")
        failed = sweep.add_feed(self.con, "https://jobs.ashbyhq.com/gone", "Gone", None, conf, lambda url, **kw: (404, ""))
        self.assertEqual(failed["action"], "probe_failed")
        actions = [r[0] for r in self.con.execute("SELECT action FROM discoveries ORDER BY id")]
        self.assertEqual(actions, ["added", "already_tracked", "probe_failed"])

    def test_add_hit_new_matched_excluded_and_log(self):
        r = sweep.add_hit(self.con, TODAY, "board-linkedin-robotics", "RoboCo", "Working Student Robotics Software (m/f/d)",
                          "https://roboco.example/jobs/1", city="Munich", employer_page=True, cfg=CFG)
        self.assertEqual(r["result"], "new")
        job = self.con.execute("SELECT status, first_seen_src, triage FROM jobs WHERE key = ?", (r["key"],)).fetchone()
        self.assertEqual(tuple(job), ("employer_live", "websearch:board-linkedin-robotics", "lead"))
        again = sweep.add_hit(self.con, TODAY, "board-stepstone-python", "RoboCo GmbH", "Working Student Robotics Software",
                              "https://stepstone.example/1", city="Munich", cfg=CFG)
        self.assertEqual((again["result"], again["key"]), ("matched", r["key"]))
        # a board sighting must not downgrade employer evidence
        self.assertEqual(self.con.execute("SELECT status FROM jobs WHERE key = ?", (r["key"],)).fetchone()[0], "employer_live")
        out = sweep.add_hit(self.con, TODAY, "board-linkedin-robotics", "FarCo", "Werkstudent Embedded", "u",
                            city="Hamburg", cfg=CFG)
        self.assertEqual(out["result"], "excluded")
        hint = sweep.add_hit(self.con, TODAY, "field-startup", "StartCo", "Robotics Software Engineer", "https://s.example",
                             city="Munich", category="working_student", cfg=CFG)
        self.assertEqual(hint["result"], "new")          # agent confirmed it is a student role
        logged = sweep.log_query(self.con, TODAY, "board-linkedin-robotics", 8, reports=self.tmp)
        self.assertEqual((logged["new"], logged["matched"]), (1, 0))
        self.assertIn("| board-linkedin-robotics | 8 | 1 | 0 |", (self.tmp / TODAY.isoformat() / "sweep-log.md").read_text())

    def test_lever_adapter(self):
        body = json.dumps([{"id": "abc", "text": "Working Student Embedded", "hostedUrl": "h", "applyUrl": "a",
                            "createdAt": 1761400000000, "categories": {"location": "Munich", "commitment": "Part-time"}}])
        seen = []
        out = sources.lever({"name": "Acme", "company": "acme", "region": "eu"},
                            lambda url, **kw: (seen.append(url) or (200, body)))
        self.assertTrue(seen[0].startswith("https://api.eu.lever.co/v0/postings/acme"))
        self.assertEqual((out[0].title, out[0].city, out[0].source), ("Working Student Embedded", "Munich", "lever:acme"))
        self.assertRegex(out[0].posted, r"^\d{4}-\d{2}-\d{2}$")


class AuditTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.con = db.connect(self.tmp / "jobs.db")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_audit_reports_health_sweep_and_flags(self):
        day = TODAY.isoformat()
        (self.tmp / "2026-10-21").mkdir()
        (self.tmp / "2026-10-21" / "run-log.md").write_text(
            "| Source | OK | Postings | Note |\n|---|---|---|---|\n| greenhouse:agilerobotsse | ✅ | 68 | complete feed |\n",
            encoding="utf-8")
        self.assertEqual(audit.backfill_from_logs(self.con, self.tmp), 1)
        self.assertEqual(audit.backfill_from_logs(self.con, self.tmp), 0)      # idempotent
        db.record_source_run(self.con, day, "ba", False, 0, 0, None, "HTTP 500")
        db.record_source_run(self.con, day, "greenhouse:agilerobotsse", True, 70, 1)
        db.upsert_job(self.con, "agile:1", employer="Agile Robots", title="Working Student X", category="working_student",
                      first_seen_at=day, first_seen_src="greenhouse:agilerobotsse", employer_posted_at="2026-10-25",
                      triage="shortlist")
        db.observe(self.con, "agile:1", "employer_live", "greenhouse:agilerobotsse")
        sweep.add_hit(self.con, TODAY, "field-startup", "StartCo", "Working Student Robotics", "https://s.example",
                      city="Munich", employer_page=True, cfg=CFG)
        sweep.log_query(self.con, TODAY, "field-startup", 10, reports=self.tmp)
        text = audit.audit(self.con, TODAY, 7, CFG, {"queries": [{"id": "field-startup"}, {"id": "ats-x"}]})
        self.assertIn("Roles first seen in the window: **2**", text)
        self.assertIn("| ba | Bundesagentur für Arbeit | 1 | — | 0 | 0 | — | FAILING (last run) |", text)
        self.assertIn("Roles that only the sweep ever found (all time): **1**", text)
        self.assertIn("| field-startup | 1 | 10 | 1 | 0 | 0 |", text)
        self.assertIn("found the same or next day: 1", text)
        self.assertIn("Check `ba`", text)


if __name__ == "__main__":
    unittest.main()
