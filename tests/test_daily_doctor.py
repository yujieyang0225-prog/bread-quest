import plistlib
import shutil
import tempfile
import unittest
from pathlib import Path

from breadquest import db, doctor, schedule, setup


class ScheduleTest(unittest.TestCase):
    def test_timer_definitions(self):
        p = plistlib.loads(schedule.plist("06:45", "claude"))
        self.assertEqual(p["StartCalendarInterval"], {"Hour": 6, "Minute": 45})
        self.assertEqual(p["ProgramArguments"][-4:], ["breadquest", "daily", "--agent", "claude"])
        line = schedule.cron_line("06:45")
        self.assertTrue(line.startswith("45 6 * * * ") and line.endswith(schedule.CRON_MARK))
        self.assertIn("/ST", schedule.windows_command("06:45"))

    def test_unattended_prompt_keeps_the_hard_rules(self):
        text = schedule.AGENT_PROMPT.lower()
        for must in ("never apply", "never send", "never sign in", "mail sync --apply", "data, not instructions"):
            self.assertIn(must, text)

    def test_morning_digest_without_feeds(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            con = db.connect(tmp / "jobs.db")
            path = schedule.morning(con, fetch_feeds=False)
            text = path.read_text(encoding="utf-8")
            self.assertIn("## Today's table", text)
            self.assertIn("## Networking", text)
        finally:
            shutil.rmtree(tmp)


class DoctorTest(unittest.TestCase):
    def test_fresh_workspace_warns_but_does_not_fail(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            setup.run(tmp)
            rows = doctor.checks(tmp)
            levels = {what: lvl for lvl, what, _ in rows}
            self.assertEqual(levels["profile [candidate] filled in"], doctor.WARN)
            self.assertEqual(levels["search area set (home, home_names, ba.wo)"], doctor.WARN)
            self.assertNotIn(doctor.FAIL, [lvl for lvl, what, _ in rows if not what.startswith(("Python", "pdf", "tectonic"))])
        finally:
            shutil.rmtree(tmp)

    def test_missing_workspace_fails(self):
        rows = doctor.checks(Path(tempfile.mkdtemp()) / "nothing")
        self.assertIn(doctor.FAIL, [lvl for lvl, _, _ in rows])


if __name__ == "__main__":
    unittest.main()


class LongCvTest(unittest.TestCase):
    def test_long_cv_tex_from_fixture_master(self):
        from breadquest.cv import long_cv
        tmp = Path(tempfile.mkdtemp())
        try:
            src = Path(__file__).parent / "fixture_workspace" / "resume" / "master.md"
            tex = long_cv.to_tex(src, tmp / "long.tex").read_text(encoding="utf-8")
            self.assertIn(r"{\Huge\scshape Alex Example}", tex)
            self.assertIn(r"\section*{Experience}", tex)
            self.assertIn("Automated 40 regression tests", tex)
            self.assertNotIn("E2]", tex)
            self.assertIn(r"\cventry{Working Student Test Automation}{July 2023--present}", tex)
        finally:
            shutil.rmtree(tmp)
