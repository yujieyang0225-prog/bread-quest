"""Run from the Job folder: python3 -m unittest discover -s pipeline/tests -t ."""

import tempfile
import unittest
from pathlib import Path

from breadquest import cli, db


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.con = db.connect(Path(self.tmp.name) / "jobs.db")
        db.upsert_job(self.con, "acme:1", employer="Acme", title="Werkstudent Embedded",
                      category="working_student", first_seen_at="2026-10-14", first_seen_src="report-a")

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def job(self):
        return self.con.execute("SELECT * FROM jobs WHERE key = 'acme:1'").fetchone()

    def test_first_seen_is_kept_on_update(self):
        db.upsert_job(self.con, "acme:1", first_seen_at="2026-10-20", first_seen_src="report-b", city="München")
        self.assertEqual(self.job()["first_seen_at"], "2026-10-14")
        self.assertEqual(self.job()["city"], "München")

    def test_new_job_defaults_to_unknown(self):
        self.assertEqual(self.job()["status"], "unknown")

    def test_latest_observation_wins_even_if_logged_out_of_order(self):
        db.observe(self.con, "acme:1", "employer_live", "feed", observed_at="2026-10-20T10:00:00+02:00")
        db.observe(self.con, "acme:1", "unknown", "old-report", observed_at="2026-10-15T10:00:00+02:00")
        self.assertEqual(self.job()["status"], "employer_live")
        n = self.con.execute("SELECT COUNT(*) FROM observations").fetchone()[0]
        self.assertEqual(n, 2)

    def test_rejects_unknown_status_and_fields(self):
        with self.assertRaises(ValueError):
            db.observe(self.con, "acme:1", "open", "feed")
        with self.assertRaises(ValueError):
            db.upsert_job(self.con, "acme:1", salary="20")

    def test_merge_moves_history_and_hides_duplicate(self):
        db.upsert_job(self.con, "acme:ba-1", employer="Acme GmbH", title="Werkstudent Embedded (DE)", category="working_student",
                      first_seen_at="2026-10-12", first_seen_src="ba", board_posted_at="2026-10-11")
        db.observe(self.con, "acme:ba-1", "third_party_only", "ba")
        db.merge(self.con, "acme:ba-1", "acme:1")
        kept = self.job()
        self.assertEqual((kept["first_seen_at"], kept["board_posted_at"]), ("2026-10-12", "2026-10-11"))
        dup = self.con.execute("SELECT triage, triage_reason FROM jobs WHERE key='acme:ba-1'").fetchone()
        self.assertEqual(tuple(dup), ("excluded", "Duplicate of acme:1"))
        n = self.con.execute("SELECT COUNT(*) FROM observations WHERE job_key='acme:1'").fetchone()[0]
        self.assertEqual(n, 1)

    def test_export_lists_job(self):
        out = Path(self.tmp.name) / "registry.md"
        cli.export(self.con, out)
        self.assertIn("Werkstudent Embedded", out.read_text())


if __name__ == "__main__":
    unittest.main()
