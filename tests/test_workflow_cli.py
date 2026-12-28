import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WorkflowCLITests(unittest.TestCase):
    def test_end_to_end_preview_import_report(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "workflow.sqlite3"
            notes = ROOT / "data/meeting_notes_example.txt"
            def run(*args):
                result = subprocess.run([sys.executable, str(ROOT / "workflow_cli.py"),
                                         "--db", str(db), *map(str, args)],
                                        check=True, capture_output=True, text=True)
                return json.loads(result.stdout)
            preview = run("preview", "demo", notes)
            self.assertFalse(db.exists())
            self.assertEqual(len(preview["items"]), 4)
            self.assertEqual(run("import", "demo", notes)["created"], 4)
            self.assertEqual(run("import", "demo", notes)["created"], 0)
            report = run("report", "--as-of", "2027-01-16")
            self.assertEqual(len(report["overdue"]), 1)
            self.assertEqual(len(report["review"]), 2)
