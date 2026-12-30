import sqlite3
import tempfile
import unittest
from pathlib import Path
from workflow.read_only import read_items
from workflow.parser import parse_notes
from workflow.store import WorkflowStore


class ReadOnlyTests(unittest.TestCase):
    def test_cli_query_does_not_create_missing_database(self):
        import subprocess, sys
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"missing.sqlite3"
            result=subprocess.run([sys.executable,"workflow_cli.py","--db",str(path),"list"],capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertFalse(path.exists())

    def test_missing_database_is_not_created(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "test.sqlite3"
            with self.assertRaises(sqlite3.Error):
                read_items(db)
            self.assertFalse(db.exists())
            with WorkflowStore(db) as store:
                store.import_items(parse_notes("m", "TASK: Draft").items)
            before = db.read_bytes()
            self.assertEqual(read_items(db)[0]["title"], "Draft")
            self.assertEqual(db.read_bytes(), before)
