"""Things a fresh clone or a pip install needs that a developer's machine hides."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from breadquest import dashboard, run, ws

REPO = Path(__file__).resolve().parents[1]


class PackagingTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git") and (REPO / ".git").exists(), "needs a git checkout")
    def test_workspace_templates_are_not_git_ignored(self):
        for f in (ws.TEMPLATES / "workspace").rglob("*"):
            if f.is_file():
                r = subprocess.run(["git", "check-ignore", "-q", str(f)], cwd=REPO)
                self.assertNotEqual(r.returncode, 0, f"{f.relative_to(REPO)} is git-ignored")

    def test_package_data_covers_every_template(self):
        text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        for pattern in ('"templates/*.json"', '"templates/workspace/**/*"', '"examples/**/*"'):
            self.assertIn(pattern, text)

    def test_english_dashboard_has_no_chinese_left(self):
        html = dashboard.localize(dashboard.TEMPLATE.read_text(encoding="utf-8"), "en")
        self.assertEqual(re.findall(r"[　-〿一-鿿＀-￯]+", html), [])

    def test_search_runs_without_employers_or_ba(self):
        cfg = {"search": {"home": [52.5, 13.4], "home_names": ["Berlin"]}}
        postings, coverage = run.collect(cfg, lambda *a, **k: None, "2026-12-10")
        self.assertEqual((postings, coverage), ([], []))


if __name__ == "__main__":
    unittest.main()
