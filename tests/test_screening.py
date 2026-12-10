"""Rules of 2026-12-07: the CV must pass the screen (keywords, spelling), Skills terms need evidence,
internships are eligible."""
import os
import tempfile
import unittest
from pathlib import Path

from breadquest import apps, db, rules, spelling


class SpellingTest(unittest.TestCase):
    def test_detects_the_postings_variant(self):
        self.assertEqual(spelling.detect("Querying databases and creating visualizations"), "US")
        self.assertEqual(spelling.detect("We analyse data and optimise processes"), "UK")
        self.assertIsNone(spelling.detect("Python and SQL"))
        self.assertIsNone(spelling.detect("visualise and visualize"))

    def test_finds_and_converts_only_listed_families(self):
        text = "Analysed logs, visualisation, 177 labelled changes, modelling. Precise noise, expertise, analysis."
        self.assertEqual(spelling.find(text, "UK"), ["Analysed", "visualisation", "labelled", "modelling"])
        us = spelling.convert(text, "US")
        self.assertEqual(us, "Analyzed logs, visualization, 177 labeled changes, modeling. "
                             "Precise noise, expertise, analysis.")
        self.assertEqual(spelling.find(us, "UK"), [])
        self.assertEqual(spelling.convert(us, "UK"), text)

    def test_licence_and_behaviour(self):
        self.assertEqual(spelling.convert("Driving licence class B, user behaviour", "US"),
                         "Driving license class B, user behavior")


class ScreeningTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.folder = self.tmp / "App"
        self.folder.mkdir()
        self._terms = apps.SKILL_TERMS

    def tearDown(self):
        apps.SKILL_TERMS = self._terms

    def write(self, created, keywords, verbatim="Creating visualizations."):
        (self.folder / "Application_Record.md").write_text(f"---\ncompany: X\nposition: Y\ncreated: {created}\n---\n\nbody\n",
                                                          encoding="utf-8")
        sec = ("## Screening keywords\n<!-- note -->\n" + "".join(f"- {k}\n" for k in keywords) + "\n") if keywords is not None else ""
        (self.folder / "Job_Description.md").write_text(f"# JD\n\n## Tasks\n- a\n\n{sec}## Original text (verbatim snapshot)\n\n{verbatim}\n",
                                                        encoding="utf-8")

    def test_parses_alternatives_stems_and_gaps(self):
        self.write("2026-12-07", ["python", "visualization / visualisation", "validat*", "database (gap: learning SQL)"])
        kws = apps.screening_keywords(self.folder)
        self.assertEqual(kws, [(["python"], None), (["visualization", "visualisation"], None), (["validat*"], None),
                               (["database"], "learning SQL")])

    def test_keyword_matching_uses_word_boundaries_and_stems(self):
        self.assertTrue(apps.keyword_found("ai", "llm and ai evaluation"))
        self.assertFalse(apps.keyword_found("ai", "detail and maintain"))
        self.assertTrue(apps.keyword_found("validat*", "validated a stream"))
        self.assertFalse(apps.keyword_found("sql", "mysqlx"))

    def test_new_folder_without_keywords_fails(self):
        self.write("2026-12-07", None)
        results = apps.screening(self.folder)
        self.assertFalse(results[0][0])

    def test_old_folder_without_keywords_is_not_reopened(self):
        self.write("2026-11-20", None)
        self.assertEqual(apps.screening(self.folder)[0][0], True)

    def test_wrong_spelling_in_letter_fails(self):
        self.write("2026-12-07", ["python"])
        (self.folder / "Cover_Letter.md").write_text("# L\n\n---\n\nI analysed and visualised data in Python.\n\n---\n",
                                                    encoding="utf-8")
        results = dict((m.split(";")[0].split(" (")[0], ok) for ok, m in apps.screening(self.folder))
        self.assertFalse(results["spelling matches the posting"])
        self.assertFalse(results["CV covers the screening keywords"])      # no CV PDF yet

    def test_skill_terms_registry(self):
        p = self.tmp / "skill-terms.md"
        p.write_text("| Term | Evidence | Note |\n|---|---|---|\n| sql | U30 | x |\n| excel | U25, T12 | |\n| nothing | | |\n",
                     encoding="utf-8")
        apps.SKILL_TERMS = p
        self.assertEqual(apps.skill_term_evidence(), {"sql": ["U30"], "excel": ["U25", "T12"]})

    def test_skill_terms_ignore_trailing_notes(self):
        md = "## Skills\n\n**Languages:** English (C1) · Driving licence class B — levels as stated. [E17]\n"
        self.assertIn("driving licence class b", apps._skill_terms(md))


class InternshipPolicyTest(unittest.TestCase):
    def test_internship_prescore_close_to_working_student(self):
        from tests.test_rules_sources import screen
        ws = screen("Werkstudent Embedded Software")["prescore"]
        intern = screen("Praktikant Embedded Software")["prescore"]
        self.assertLessEqual(ws - intern, 2)

    def test_daily_task_has_no_working_student_only_rule(self):
        text = (apps.ws.CODE.parent / "docs" / "playbook.md").read_text(encoding="utf-8")
        self.assertNotIn("working-student only\n", text)
        self.assertNotIn("no pure internships", text)
        self.assertNotIn("reference only this semester", text)
        self.assertIn("Screening keywords", text)


if __name__ == "__main__":
    unittest.main()


class GapPhraseTests(unittest.TestCase):
    """CV and letter never mention a missing skill or experience."""

    def test_finds_english_and_german_gap_phrases(self):
        from breadquest import apps
        for text in ("IT controlling is new to me.", "I am deepening my SQL now.", "SQL (learning)",
                     "I have no consulting internship.", "Ich lerne gerade Python.", "SAP ist neu für mich.",
                     "Ich habe noch keine Erfahrung mit Ariba."):
            self.assertTrue(apps.gap_phrases(text), text)

    def test_ignores_normal_claims(self):
        from breadquest import apps
        for text in ("Reached 0 false alarms on both control versions.", "I can start full-time in February 2027.",
                     "Learning rate tuned for the SNN.", "Machine learning course at university."):
            self.assertEqual(apps.gap_phrases(text), [], text)

    def test_master_cv_is_clean(self):
        from breadquest import apps
        self.assertEqual(apps.gap_phrases(apps.MASTER.read_text(encoding="utf-8")), [])

    def test_daily_task_has_no_learning_plan_rule(self):
        from pathlib import Path
        text = Path(__file__).resolve().parents[1].joinpath("docs", "playbook.md").read_text(encoding="utf-8")
        self.assertNotIn("as a learning plan", text)
        self.assertNotIn("honest about the", text)
        self.assertNotIn("candid\n      about the main gap", text)
