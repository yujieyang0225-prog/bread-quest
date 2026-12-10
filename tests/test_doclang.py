import shutil
import tempfile
import unittest
from pathlib import Path

from breadquest import apps, db, doclang

DE_AD = """Werkstudent Embedded Software (m/w/d). Deine Aufgaben: Du unterstützt unser Team bei der Entwicklung
von Firmware für Sensoren und bist für Tests verantwortlich. Dein Profil: Studium der Elektrotechnik, sehr gute
Deutschkenntnisse und gute Englischkenntnisse. Wir bieten flexible Arbeitszeiten und ein tolles Team."""
DE_INTL = DE_AD + " Unsere Arbeitssprache ist Englisch, du arbeitest in einem internationalen Team."
EN_AD = """Working Student Robotics. You will support our team in building perception software and you are
responsible for tests. Requirements: studies in computer science, Python and C++. German is a plus."""
EN_DE_REQ = EN_AD.replace("German is a plus.", "Fluent German (C1) is required.")
ASK_EN = DE_AD + " Bitte sende uns deine Bewerbungsunterlagen auf Englisch."


class DocLangTest(unittest.TestCase):
    def test_forks(self):
        self.assertEqual(doclang.recommend(DE_AD, ["German (C1)"])["fork"], "DE")
        self.assertEqual(doclang.recommend(DE_INTL, ["German (C1)"])["fork"], "MIXED")
        self.assertEqual(doclang.recommend(EN_AD, ["German (C1)"])["fork"], "EN")
        self.assertEqual(doclang.recommend(ASK_EN, ["German (C1)"])["fork"], "EN")

    def test_notes_for_weak_german_and_required_german(self):
        rec = doclang.recommend(DE_AD, ["German (A2)"])
        self.assertEqual(rec["confidence"], "medium")
        self.assertTrue(any("below B2" in n for n in rec["notes"]))
        self.assertTrue(any("German is required" in n for n in doclang.recommend(EN_DE_REQ, [])["notes"]))

    def test_level_parsing(self):
        self.assertEqual(doclang.german_level(["English (C1)", "Deutsch (B2)"]), 4)
        self.assertEqual(doclang.german_level(["German, native"]), 7)
        self.assertIsNone(doclang.german_level(["English"]))


class ForkFolderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.master = self.tmp / "master.md"
        self.master.write_text("# Alex\n\n## Profile\n\nBuilt test tools for sensors. [E1]\n", encoding="utf-8")
        self.con = db.connect(self.tmp / "jobs.db")
        db.upsert_job(self.con, "acme:1", employer="Acme", title="Werkstudent Firmware", category="working_student",
                      first_seen_at="2026-12-01", first_seen_src="test", doc_lang="DE")
        self.con.commit()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_german_fork_uses_german_master_or_falls_back(self):
        f = apps.new(self.con, key="acme:1", root=self.tmp / "apps", master=self.master)
        meta, body = apps.read_record(f)
        self.assertEqual((meta["doc_fork"], meta["cv_language"], meta["language"]), ("MIXED", "EN", "DE"))
        self.assertIn("master.de.md does not exist", body)
        shutil.rmtree(self.tmp / "apps")
        (self.tmp / "master.de.md").write_text("# Alex\n\n## Profil\n\nTestwerkzeuge für Sensoren entwickelt. [E1]\n",
                                               encoding="utf-8")
        f = apps.new(self.con, key="acme:1", root=self.tmp / "apps", master=self.master)
        meta, _ = apps.read_record(f)
        self.assertEqual((meta["doc_fork"], meta["cv_language"]), ("DE", "DE"))
        self.assertIn("Profil", (f / "CV_Tailored_Source.md").read_text(encoding="utf-8"))
        self.assertIn("Mit freundlichen Grüßen", (f / "Cover_Letter.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
