import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ExtendedCLITests(unittest.TestCase):
    def test_batch_preview_and_metadata_amendment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = root / "test.sqlite3"
            (root / "m.txt").write_text("TASK: Follow up")
            def run(*args):
                return subprocess.check_output([sys.executable, str(ROOT / "workflow_cli.py"),
                                                "--db", str(db), *map(str, args)], text=True)
            item = json.loads(run("batch", root))["items"][0]
            self.assertFalse(db.exists())
            self.assertEqual(json.loads(run("batch", root, "--commit"))["created"], 1)
            self.assertTrue(json.loads(run("amend", item["item_id"], "--actor", "Reviewer",
                                           "--owner", "Alex", "--due", "2027-01-18"))["changed"])
            self.assertEqual(json.loads(run("list", "--owner", "Alex"))[0]["due"], "2027-01-18")
            self.assertIn("Follow up", run("export", "--owner", "Alex"))
            self.assertEqual(json.loads(run("metrics"))["missing_owner"], 0)
