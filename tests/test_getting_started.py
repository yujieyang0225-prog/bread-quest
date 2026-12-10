"""Onboarding features: setup, evidence bank, CV audit, direction check and lanes, networking funnel."""
import datetime as dt
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from breadquest import cvaudit, db, evidence, explore, net, rules, setup


class SetupTest(unittest.TestCase):
    def test_creates_templates_and_never_overwrites(self):
        home = Path(tempfile.mkdtemp())
        try:
            made = setup.run(home)
            self.assertIn("profile.toml", made)
            self.assertTrue((home / "resume" / "master.md").exists())
            (home / "profile.toml").write_text("[candidate]\nname = 'Mine'\n", encoding="utf-8")
            self.assertNotIn("profile.toml", setup.run(home))
            self.assertIn("Mine", (home / "profile.toml").read_text(encoding="utf-8"))
        finally:
            shutil.rmtree(home)


class EvidenceTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_new_ids_gaps_and_confirm(self):
        evidence.new("Thesis", "education", "Uni", "M.Sc.", "2025-01 – 2025-09", d=self.d)
        p = evidence.new("Sensor test rig", "project", d=self.d)
        self.assertTrue(p.name.startswith("E2-"))
        e = evidence.load(self.d)[1]
        self.assertIn("not confirmed by you yet", evidence.gaps(e))
        self.assertIn("no Result: what changed because of it?", evidence.gaps(e))
        evidence.confirm("E2", self.d)
        self.assertEqual(evidence.load(self.d)[1]["fields"]["confirmed"], "yes")

    def test_check_flags_unknown_and_unconfirmed_citations(self):
        evidence.new("Thesis", "education", dates="2025", d=self.d)
        master = self.d / "master.md"
        master.write_text("- Did a thing. [E1]\n- Did another. [E7]\n", encoding="utf-8")
        results = dict((msg.split(" (")[0], ok) for ok, msg in evidence.check(master, self.d))
        self.assertFalse(results["master CV cites only existing evidence"])
        self.assertFalse(results["master CV cites only confirmed evidence"])

    def test_linkedin_export_becomes_unconfirmed_drafts(self):
        export = self.d / "export"
        export.mkdir()
        (export / "Positions.csv").write_text("Company Name,Title,Description,Location,Started On,Finished On\n"
                                              "Example GmbH,Working Student,Built tests,Berlin,Jul 2023,\n",
                                              encoding="utf-8")
        raw, drafts = evidence.import_file(export, d=self.d / "ev")
        self.assertEqual(len(drafts), 1)
        e = evidence.load(self.d / "ev")[0]
        self.assertEqual(e["fields"]["confirmed"], "no")
        self.assertIn("present", e["fields"]["dates"])
        self.assertTrue(raw.exists())


class CvAuditTest(unittest.TestCase):
    def test_stale_vague_and_missing_contact(self):
        d = Path(tempfile.mkdtemp())
        try:
            cv = d / "old.md"
            cv.write_text("# Sam\n\nExperience\n\nShop GmbH, 2018 – 2019\n- Responsible for various tasks\n"
                          "- Helped with the website\n- Responsible for orders\n\nSkills: MS Office, Internet\n"
                          "Date of birth: 1.1.2000\n", encoding="utf-8")
            areas = [f["area"] for f in cvaudit.audit(cv, dt.date(2026, 12, 10))]
            for area in ("dates", "results", "wording", "skills", "contact", "personal"):
                self.assertIn(area, areas)
        finally:
            shutil.rmtree(d)


class ExploreAndLanesTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_stats_marks_supported_terms(self):
        ads = self.d / "data-analysis"
        ads.mkdir()
        for i in range(4):
            (ads / f"{i}.md").write_text(f"We need SQL and Tableau dashboards for reporting. Ad {i}.", encoding="utf-8")
        r = explore.stats(self.d, evidence_text="I wrote SQL queries.")["data-analysis"]
        terms = {t: s for t, _, s in r["terms"]}
        self.assertTrue(terms["sql"])
        self.assertFalse(terms["tableau"])

    def test_lanes_drive_screening(self):
        path = self.d / "lanes.json"
        data = explore.lanes_add("marketing analytics", ["analytics", "marketing"], ["analytics"], ["sales"], path)
        cfg = {"home_names": ["Berlin"], "categories": ["working_student", "entry_level"], **data}
        kept = rules.screen("Werkstudent Marketing Analytics", "Berlin", None, None, cfg)
        self.assertIsNone(kept["excluded"])
        self.assertEqual(kept["lane"], "marketing analytics")
        self.assertTrue(rules.screen("Werkstudent Sales", "Berlin", None, None, cfg)["excluded"])
        junior = rules.screen("Junior Marketing Analyst", "Berlin", None, None, cfg)
        self.assertEqual(junior["category"], "entry_level")
        self.assertIsNone(junior["excluded"])
        cfg["categories"] = ["working_student"]
        self.assertIn("entry level", rules.screen("Junior Marketing Analyst", "Berlin", None, None, cfg)["excluded"])


class NetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.con = db.connect(self.tmp / "jobs.db")

    def tearDown(self):
        self.con.close()
        shutil.rmtree(self.tmp)

    def test_stages_furthest_followups_and_ignore(self):
        a = net.add(self.con, "Sam Lee", "Example GmbH", date="2026-12-01")
        net.log(self.con, a, "coffee_chat", "2026-12-03")
        c = net.log(self.con, a, "referral", "2026-12-05", application="applications/Example/Role")
        self.assertEqual(c["furthest"], "referral")
        net.log(self.con, a, "declined", "2026-12-20")
        self.assertEqual(net.all_contacts(self.con)[0]["furthest"], "referral")
        self.assertEqual(net.referred_folders(self.con), {"applications/Example/Role"})
        b = net.add(self.con, "Kim", "Other AG", date="2026-11-01")
        self.assertEqual(net.expire(self.con, dt.date(2026, 11, 20)), [b])
        n = net.add(self.con, "Lu", "Third SE", date="2026-12-01", stage="connected")
        self.assertEqual([f["id"] for f in net.followups(self.con, dt.date(2026, 12, 9))], [n])


if __name__ == "__main__":
    unittest.main()
