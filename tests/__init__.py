"""Tests run against a fictional candidate in tests/fixture_workspace, never against a real workspace."""
import os
from pathlib import Path

os.environ["BREADQUEST_HOME"] = str(Path(__file__).resolve().parent / "fixture_workspace")
