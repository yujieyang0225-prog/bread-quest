"""niche names explained at first mention, letter numbers agree with the CV, outcomes report."""
import datetime as dt
import shutil
import tempfile
import unittest
from pathlib import Path

from breadquest import apps, db, outcomes, polish

GLOSSES = """| Name | Explaining words (any one) | Evidence |
|---|---|---|
| Atlas | spiking neural network / neuromorphic | H |
| VL6180X | time-of-flight / distance sensor | B |
| CANoe | can bus / can traffic / vector | T |
"""


class GlossTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "g.md").write_text(GLOSSES, encoding="utf-8")
        self.g = polish.load_glosses(self.tmp / "g.md")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_loads_rows_and_skips_header(self):
        self.assertEqual(self.g["Atlas"], ["spiking neural network", "neuromorphic"])
        self.assertNotIn("Name", self.g)

    def test_first_mention_needs_an_explaining_word_nearby(self):
        good = "Atlas: Spiking Neural Network on a Neuromorphic Chip. Later Atlas again."
        self.assertEqual(polish.unexplained(good, self.g), [])
        bad = "Measured 10.1 ms (VL6180X) against a height gauge."
        self.assertEqual(len(polish.unexplained(bad, self.g)), 1)
        self.assertIn("VL6180X", polish.unexplained(bad, self.g)[0])
        self.assertEqual(polish.unexplained("time-of-flight sensors (VL6180X)", self.g), [])

    def test_the_name_itself_is_no_explanation(self):
        # "can" inside "CANoe" or inside "scan" must not count as "can bus"
        self.assertEqual(len(polish.unexplained("Ran scans in CANoe.", self.g)), 1)
        self.assertEqual(polish.unexplained("analysed CAN traffic with Vector CANoe", self.g), [])

    def test_skills_list_is_exempt(self):
        cv = "Projects\nBuilt a thing.\nSkills\nTools  Vector CANoe, VL6180X\n"
        self.assertEqual(polish.unexplained(polish.without_skills(cv), self.g), [])

    def test_unknown_names_skip_posting_words_mail_and_common_terms(self):
        text = "mail me at someone@gmail.com. Used Python, GPT-5.1, int8, ESP32, OP07 and FooBar2 with ROS."
        self.assertEqual(polish.unknown_names(text, self.g, "We use FooBar2."), ["OP07"])


class LetterTest(unittest.TestCase):
    CV = ("Working Student · Example GmbH 07/2021 – 10/2025\n"
          "Enabled board-free testing with 63 automated tests and 2,396 windows; 96% precision.\n"
          "Team Member 11/2023 – 09/2024")

    def test_conflicting_number_fails(self):
        fails, warns = polish.letter_conflicts("I kept the chip testable with 60 automated tests.", self.CV)
        self.assertEqual(len(fails), 1)
        self.assertIn("63 automated tests", fails[0])

    def test_matching_and_german_formatted_numbers_pass(self):
        fails, warns = polish.letter_conflicts("Mit 63 automatisierten Tests prüfte ich 2.396 Fenster bei 96 % "
                                               "Präzision.", self.CV)
        self.assertEqual((fails, warns), ([], []))

    def test_number_missing_from_cv_is_only_a_warning(self):
        fails, warns = polish.letter_conflicts("I supported 40 users in GPT-5.1 trials.", self.CV)
        self.assertEqual(fails, [])
        self.assertEqual(len(warns), 1)

    def test_durations_must_match_a_cv_range(self):
        today = dt.date(2026, 12, 9)
        self.assertEqual(polish.duration_problems("Over four years at Example GmbH taught me ...", self.CV, today), [])
        self.assertEqual(polish.duration_problems("In vier Jahren bei Example GmbH ...", self.CV, today), [])
        self.assertEqual(polish.duration_problems("For about 11 months in a student racing team ...", self.CV, today), [])
        self.assertEqual(len(polish.duration_problems("Six years of embedded work ...", self.CV, today)), 1)
        self.assertEqual(len(polish.duration_problems("More than five years ...", self.CV, today)), 1)


class OutcomesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "Job_Applications"
        self.con = db.connect(self.tmp / "jobs.db")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def app(self, key, posted, src, sent, status, score, history=""):
        db.upsert_job(self.con, key, employer=key, title="Working Student X", category="working_student",
                      first_seen_at=posted, first_seen_src=src, employer_posted_at=posted)
        f = self.root / key / "Role"
        f.mkdir(parents=True)
        apps.write_record(f, {"company": key, "position": "Role", "registry_key": key, "status": status,
                              "submitted": sent, "match_score": score},
                          "## Status history\n\n| Date | Status | Note |\n|---|---|---|\n" + history)

    def test_groups_by_age_source_and_fit(self):
        self.app("a", "2026-11-01", "greenhouse:a", "2026-11-02", "interview", 80)
        self.app("b", "2026-10-01", "websearch:q1", "2026-11-02", "applied", 60)
        self.app("c", "2026-11-01", "ba", "2026-11-03", "rejected", 75,
                 "| 2026-11-10 | interview | event: interview-invite |\n| 2026-11-20 | rejected | no |\n")
        self.con.commit()
        rows = {r["company"]: r for r in outcomes.collect(self.con, self.root)}
        self.assertEqual(rows["a"]["age_bucket"], "0–3 days")
        self.assertEqual(rows["b"]["age_bucket"], "over 30 days")
        self.assertEqual(rows["b"]["source"], "web-search sweep")
        self.assertEqual(rows["c"]["source"], "Bundesagentur feed")
        self.assertEqual(rows["c"]["outcome"], "interview")      # invited, then rejected: still counts
        text = outcomes.report(self.con, self.root, dt.date(2026, 12, 9))
        self.assertIn("| 0–3 days | 2 | 2 | 0 | 0 | 100% |", text)
        self.assertIn("Small sample", text)


if __name__ == "__main__":
    unittest.main()
