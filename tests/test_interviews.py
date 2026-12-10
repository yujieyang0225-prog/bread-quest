"""Offline tests for follow-ups, reply/interview events and the story-bank check."""

import datetime as dt
import tempfile
import unittest
from pathlib import Path

from breadquest import apps, db, interviews


class EventsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "Job_Applications"
        self.con = db.connect(self.tmp / "jobs.db")
        db.upsert_job(self.con, "acme:1", employer="Acme", title="Working Student Embedded", category="working_student",
                      first_seen_at="2026-10-01", first_seen_src="test")
        self.folder = self.root / "Acme" / "Working_Student_Embedded_1"
        self.folder.mkdir(parents=True)
        meta = {"company": "Acme", "position": "Working Student Embedded", "registry_key": "acme:1",
                "status": "applied", "submitted": "2026-10-20"}
        apps.write_record(self.folder, meta, apps.add_history("# Record\n", "applied", "sent", "2026-10-20"))

    def due(self, day):
        return interviews.due(self.folder, dt.date.fromisoformat(day))

    def test_waiting_then_first_and_second_follow_up(self):
        self.assertEqual(self.due("2026-10-30")["action"], "waiting")
        d = self.due("2026-11-03")
        self.assertEqual((d["action"], d["when"], d["urgent"]), ("follow-up due", "2026-11-03", True))
        interviews.log_event(self.con, self.folder, "follow-up", "email to HR", "2026-11-03")
        self.assertEqual(self.due("2026-11-10")["action"], "waiting")
        self.assertEqual(self.due("2026-11-13")["action"], "follow-up due (second)")
        interviews.log_event(self.con, self.folder, "follow-up", "LinkedIn", "2026-11-13")
        self.assertIn("stop chasing", self.due("2026-11-23")["action"])

    def test_reply_resets_the_clock(self):
        interviews.log_event(self.con, self.folder, "reply", "still reviewing", "2026-11-01")
        self.assertEqual(self.due("2026-11-10")["action"], "waiting")
        self.assertEqual(self.due("2026-11-15")["when"], "2026-11-15")

    def test_interview_invite_sets_status_date_registry_and_reminders(self):
        status = interviews.log_event(self.con, self.folder, "interview-invite", "on site", "2026-11-02",
                                      at="2026-11-11 15:00")
        self.assertEqual(status, "interview")
        meta, body = apps.read_record(self.folder)
        self.assertEqual((meta["status"], meta["interview_at"]), ("interview", "2026-11-11 15:00"))
        self.assertEqual(self.con.execute("SELECT user_action FROM jobs WHERE key='acme:1'").fetchone()[0], "interview")
        d = self.due("2026-11-05")
        self.assertTrue(d["urgent"])
        self.assertIn("no Interview_Prep file yet", d["action"])
        (self.folder / "Interview_Prep_2026-11-11.md").write_text("prep")
        self.assertFalse(self.due("2026-11-05")["urgent"])
        # The day after: thank-you note due, then waiting, then ask about the next step.
        interviews.log_event(self.con, self.folder, "interview-held", "went well", "2026-11-11")
        self.assertIn("thank-you", self.due("2026-11-12")["action"])
        interviews.log_event(self.con, self.folder, "thank-you", "", "2026-11-12")
        self.assertEqual(self.due("2026-11-14")["action"], "waiting for their decision")
        self.assertEqual(self.due("2026-11-18")["action"], "ask about the next step")

    def test_rejection_ends_reminders(self):
        interviews.log_event(self.con, self.folder, "rejection", "no feedback", "2026-11-04")
        self.assertIsNone(self.due("2026-11-20"))
        self.assertEqual([r["status"] for r in interviews.history(apps.read_record(self.folder)[1])],
                         ["applied", "rejected"])

    def test_shortcut_folders_are_not_counted_twice(self):
        sent = self.root / "_Sent"
        sent.mkdir()
        (sent / "2026-10-20 · applied · Acme").symlink_to(self.folder)
        self.assertEqual(apps.all_folders(self.root), [self.folder])
        self.assertEqual(len(interviews.followups(dt.date(2026, 11, 3), self.root)), 1)

    def test_unknown_event_and_bad_time(self):
        with self.assertRaises(ValueError):
            interviews.log_event(self.con, self.folder, "ghosted")
        with self.assertRaises(ValueError):
            interviews.log_event(self.con, self.folder, "interview-invite", at="next Wednesday")


class StoryBankTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.evidence = self.tmp / "source-map.md"
        self.evidence.write_text("| H2 | failed at window 337; 2,396 windows matched over 20 min |\n| U06 | x |\n")
        self.bank = self.tmp / "story-bank.md"

    def check(self, text):
        self.bank.write_text(text)
        return interviews.check_stories(self.bank, [self.evidence])

    def test_traceable_story_passes(self):
        res = self.check("# Bank\n\n### Window 337\n**Evidence:** H2, U06\n- **S (Situation):** it failed at window 337.\n"
                         "- **R (Result):** 2,396 windows matched in 20 min.\n- **Reflection:** I learned 1000 things.\n")
        self.assertTrue(all(ok for ok, _ in res), res)

    def test_invented_number_and_unknown_id_fail(self):
        res = self.check("### Leak\n**Evidence:** H2, Z9\n- **R (Result):** 40% faster over 2,396 windows.\n")
        bad = [m for ok, m in res if not ok]
        self.assertTrue(any("unknown IDs Z9" in m for m in bad), bad)
        self.assertTrue(any("NOT in any evidence file: 40" in m for m in bad), bad)

    def test_missing_evidence_line_fails(self):
        self.assertFalse(self.check("### No source\n- **A (Action):** did things.\n")[0][0])


if __name__ == "__main__":
    unittest.main()
