import csv
import os
import tempfile
import sys
import unittest
import shutil
from pathlib import Path

from breadquest import apps, db

MASTER = """# Alex Example

**Embedded Software | Working Student**

Munich · mail@example.com

## Profile

M.Sc. student. [E01]

## Selected Projects

**Atlas | Chip**
Example Hackathon 2026 · October 2026

- Matched 1,451/1,451 windows by fixing import bugs. [H1]
- Enabled board-free testing with 63 tests. [H4]

## Skills

**Programming:** Python, C.
"""


class AppsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "Job_Applications"
        self.master = self.tmp / "master.md"
        self.master.write_text(MASTER, encoding="utf-8")
        (self.tmp / "source-map.md").write_text("| H1 | x |\n| H4 | y |\n| E01 | z |\n", encoding="utf-8")
        self._evidence = apps.EVIDENCE
        apps.EVIDENCE = [self.tmp / "source-map.md"]
        self.con = db.connect(self.tmp / "jobs.db")
        db.upsert_job(self.con, "acme:hrc1", employer="Acme Semiconductors", title="Working Student – Embedded SW & HW Lab (f/m/div)",
                      req_id="HRC1", category="working_student", first_seen_at="2026-10-22", first_seen_src="test",
                      apply_url="https://example.com/job", fit_score=80)
        self.con.commit()

    def tearDown(self):
        apps.EVIDENCE = self._evidence
        for p in sorted(self.tmp.rglob("*"), reverse=True):   # frozen snapshots are read-only
            os.chmod(p, 0o755 if p.is_dir() else 0o644)

    def make(self):
        return apps.new(self.con, key="acme:hrc1", root=self.root, master=self.master)

    def test_folder_name_is_company_title_and_job_id(self):
        f = apps.folder_for("Quantum-Systems GmbH", "Working Student – Embedded Software & HW (m/f/d)", "JR-123", self.root)
        self.assertEqual(f.parent.name, "Quantum_Systems_GmbH")
        self.assertEqual(f.name, "Working_Student_Embedded_Software_and_HW_JR_123")

    def test_new_creates_files_and_links_registry(self):
        f = self.make()
        for name in apps.REQUIRED_FILES + ("Cover_Letter.md",):
            self.assertTrue((f / name).exists(), name)
        meta, body = apps.read_record(f)
        self.assertEqual((meta["company"], meta["job_id"], meta["match_score"], meta["status"]), ("Acme Semiconductors", "HRC1", "80", "drafted"))
        row = self.con.execute("SELECT user_action, application_file FROM jobs WHERE key='acme:hrc1'").fetchone()
        self.assertEqual(row[0], "drafted")
        self.assertTrue(row[1].rstrip("/").endswith(f.name))
        with self.assertRaises(FileExistsError):
            self.make()

    def test_new_from_pasted_jd_registers_job(self):
        f = apps.new(self.con, employer="Beta Robotics", title="Working Student Robot Software",
                     url="https://example.com/beta-robotics", root=self.root, master=self.master)
        self.assertTrue(f.exists())
        self.assertIsNotNone(self.con.execute("SELECT 1 FROM jobs WHERE employer='Beta Robotics'").fetchone())

    def test_history_rows_append_in_order(self):
        body = apps.add_history("x\n## Status history\n\n| Date | Status | Note |\n|---|---|---|\n| d1 | drafted | a |\n\n## Notes\n",
                                "applied", "sent", "d2")
        self.assertIn("| d1 | drafted | a |\n| d2 | applied | sent |\n\n## Notes", body)

    def test_diff_shows_before_after_and_flags_keyword_stuffing(self):
        f = self.make()
        src = f / "CV_Tailored_Source.md"
        text = src.read_text(encoding="utf-8")
        text = text.replace("Enabled board-free testing with 63 tests. [H4]",
                            "Enabled board-free regression testing with 63 Python tests in CI-free setup. [H4]")
        text = text.replace("**Programming:** Python, C.", "**Programming:** Python, C, AWS, Kubernetes.")
        text = text.replace("- Matched 1,451", "- Built a ROS stack. [H99]\n- Matched 1,451")
        src.write_text(text, encoding="utf-8")
        table, warnings = apps.diff(f, master=self.master)
        self.assertIn("| H4 | rewritten | Enabled board-free testing with 63 tests.", table)
        self.assertTrue(any("aws" in w and "kubernetes" in w for w in warnings))
        self.assertTrue(any("H99" in w for w in warnings))
        self.assertIn("| H4 | rewritten", (f / "CV_Change_Log.md").read_text(encoding="utf-8"))

    def test_submit_freezes_files_and_never_overwrites(self):
        f = self.make()
        (f / apps.UPLOAD_CV).write_bytes(b"%PDF-1.4 test")
        snap = apps.submit(self.con, f, "2026-10-22")
        self.assertTrue((snap / "MANIFEST.sha256").exists())
        self.assertFalse(os.access(snap / apps.UPLOAD_CV, os.W_OK))
        meta, body = apps.read_record(f)
        self.assertEqual((meta["status"], meta["submitted"]), ("applied", "2026-10-22"))
        self.assertIn("| 2026-10-22 | applied |", body)
        self.assertEqual(self.con.execute("SELECT user_action FROM jobs WHERE key='acme:hrc1'").fetchone()[0], "applied")
        with self.assertRaises(FileExistsError):
            apps.submit(self.con, f, "2026-10-22")
        # Editing the working copy later does not touch the frozen one.
        (f / apps.UPLOAD_CV).write_bytes(b"%PDF-1.4 improved")
        self.assertEqual(apps.verify(f), [])
        os.chmod(snap, 0o755); os.chmod(snap / apps.UPLOAD_CV, 0o644)
        (snap / apps.UPLOAD_CV).write_bytes(b"tampered")
        self.assertTrue(apps.verify(f)[0].endswith("changed after submission"))

    def test_tracker_has_one_row_per_application(self):
        f = self.make()
        apps.new(self.con, employer="Acme Semiconductors", title="Working Student – Microcontroller Communication", job_id="HRC2",
                 root=self.root, master=self.master)
        apps.set_status(self.con, f, "interview", "call on Friday", "2026-11-02")
        with open(self.root / "Application_Tracker.csv", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), 2)
        self.assertEqual(list(rows[0].keys()), list(apps.TRACKER_COLUMNS))
        self.assertEqual(rows[0]["status"], "interview")      # interviews sort first
        self.assertTrue(rows[0]["folder_path"].endswith("Working_Student_Embedded_SW_and_HW_Lab_HRC1"))

    def test_find_matches_every_word(self):
        f = self.make()
        self.assertEqual([x[0] for x in apps.find("acme lab", self.root)], [f])
        self.assertEqual(apps.find("acme robotics", self.root), [])

    def test_check_accepts_postings_without_a_letter(self):
        f = self.make()
        meta, body = apps.read_record(f)
        meta["letter"] = "none"
        apps.write_record(f, meta, body)
        (f / "Form_Answers.md").write_text("Two sentences: built things.\n", encoding="utf-8")
        results = dict((msg, ok) for ok, msg in apps.check(f))
        self.assertTrue(results["no cover letter: the posting asks for none (record: letter: none)"])
        self.assertTrue(results["Form_Answers.md filled in (no TODO)"])

    @unittest.skipUnless(sys.platform == "darwin", "Finder tags exist only on macOS")
    def test_applied_folder_gets_a_finder_tag(self):
        f = self.make()
        apps.set_status(self.con, f, "applied", "sent", "2026-10-24")
        self.assertEqual(apps.finder_tags(f), ["Applied"])
        apps.set_status(self.con, f, "interview", "call", "2026-10-30")
        self.assertEqual(apps.finder_tags(f), ["Interview"])

    def test_repeated_openers_flags_reused_verbs(self):
        bc = apps._load_build_cv()
        self.assertEqual(bc.repeated_openers(["Built a tool", "Built tests", "Traced a bug", "built, again"]), {"built": 3})
        self.assertEqual(bc.repeated_openers(["Orchestrated agents", "Developed a dashboard"]), {})

    @unittest.skipUnless(shutil.which("tectonic"), "LaTeX CV build needs Tectonic")
    def test_latex_cv_counts_bullet_lines(self):
        lx = apps._load_latex_cv()
        with tempfile.TemporaryDirectory() as d:
            src, tex = Path(d) / "m.md", Path(d) / "m.tex"
            long = "Measured " + "a very long bullet with many words " * 8
            src.write_text("# Test\n\n**Tag**\n\nMunich\n\n## Engineering Experience\n\n**Org | Working Student**\n"
                           f"Munich · July 2021–October 2025\n\n- Built **one** short & 50% thing [X1]\n- {long} [X2]\n",
                           encoding="utf-8")
            lx.build_tex(str(src), str(tex), one_page=True, keep_ids=["X1", "X2"])
            pages, rows = lx.compile_tex(str(tex))
        self.assertEqual(pages, 1)
        self.assertEqual(rows[0], (1, "Built one short & 50% thing"))
        self.assertGreater(rows[1][0], 2)

    def test_check_fails_on_templates(self):
        f = self.make()
        results = dict((msg, ok) for ok, msg in apps.check(f))
        self.assertFalse(results["Job_Description.md filled in (no TODO), incl. verbatim text"])
        self.assertFalse(results["Hiring_Manager_Review.md: initial review and re-review complete"])


class RetiredNamesTest(unittest.TestCase):
    def test_old_hackathon_name_is_flagged(self):
        self.assertEqual(apps.retired_names("Beim OldHack-Hackathon liefen 63 Tests."),
                         ["OldHack → Example Hackathon 2026"])
        self.assertEqual(apps.retired_names("At the Example Hackathon 2026 we ..."), [])


if __name__ == "__main__":
    unittest.main()
