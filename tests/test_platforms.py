"""job-platform scan (LinkedIn, StepStone, Indeed, Xing list pages recorded as board-only leads)."""
import datetime as dt
import shutil
import tempfile
import unittest
from pathlib import Path

from breadquest import db, outcomes, run, sweep


class PlatformTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.con = db.connect(self.tmp / "jobs.db")
        self.cfg = run.load_config()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_config_ids_are_platform_prefixed_and_unique(self):
        rows = sweep.platforms()
        self.assertTrue(rows)
        self.assertEqual({r["platform"] for r in rows}, {"linkedin", "stepstone", "indeed", "xing"})

    def test_batch_records_board_only_dedups_and_skips_incomplete(self):
        day = dt.date(2026, 12, 9)
        hit = {"employer": "Gamma Systems AG", "title": "Werkstudent AI & Systems Engineering (m/w/d)",
               "url": "https://www.linkedin.com/jobs/view/4497469063", "city": "München", "posted": "2026-12-08"}
        res = sweep.add_batch(self.con, day, "platform-linkedin-hw",
                              [hit, dict(hit), {"employer": "", "title": "Werkstudent X", "url": "u"}], self.cfg)
        self.assertEqual([r["result"] for r in res], ["new", "matched", "skipped"])
        row = self.con.execute("SELECT first_seen_src, board_posted_at, official_url FROM jobs").fetchone()
        self.assertEqual(row["first_seen_src"], "websearch:platform-linkedin-hw")
        self.assertEqual(row["board_posted_at"], "2026-12-08")
        self.assertIsNone(row["official_url"])          # a platform list page is never the employer's page

    def test_outcomes_label(self):
        self.assertEqual(outcomes.source_kind("websearch:platform-xing-tech"), "job platform scan")
        self.assertEqual(outcomes.source_kind("websearch:board-linkedin-ai"), "web-search sweep")


if __name__ == "__main__":
    unittest.main()
