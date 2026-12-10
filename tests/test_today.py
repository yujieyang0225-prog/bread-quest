"""Offline tests for the on-demand morning shortlist."""

import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from breadquest import apps, db, today


class TodayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.con = db.connect(self.tmp / "jobs.db")
        for key, fit, seen, triage in (("a:1", 80, "2026-12-01", "shortlist"), ("b:1", 55, "2026-12-09", "candidate"),
                                       ("c:1", 40, "2026-12-09", "stretch"), ("d:1", 90, "2026-12-09", "shortlist")):
            db.upsert_job(self.con, key, employer=key[0].upper(), title="Working Student", category="working_student",
                          first_seen_at=seen, first_seen_src="test", triage=triage, fit_score=fit)
        self.con.execute("UPDATE jobs SET status = 'employer_live'")
        db.upsert_job(self.con, "d:1", user_action="drafted")
        self.patch = mock.patch.object(apps, "ROOT", self.tmp)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def test_fresh_first_then_fit_and_only_untouched_open_roles(self):
        rows, _, _ = today.shortlist(self.con, dt.date(2026, 12, 10))
        self.assertEqual([r["key"] for r in rows], ["b:1", "a:1"])     # b is fresh; c is stretch; d has a folder

    def test_not_picked_within_two_days_is_passed(self):
        today.shortlist(self.con, dt.date(2026, 12, 10))
        _, passed, _ = today.shortlist(self.con, dt.date(2026, 12, 11))
        self.assertEqual(passed, [])
        rows, passed, _ = today.shortlist(self.con, dt.date(2026, 12, 12))
        self.assertEqual(sorted(passed), ["a:1", "b:1"])
        self.assertEqual(rows, [])

    def test_pick_numbers_and_ranges(self):
        _, _, path = today.shortlist(self.con, dt.date(2026, 12, 10))
        self.assertEqual([r["key"] for r in today.pick(path, "2,1-2")], ["a:1", "b:1"])
        with self.assertRaises(ValueError):
            today.pick(path, "5")


if __name__ == "__main__":
    unittest.main()
