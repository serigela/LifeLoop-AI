import sqlite3
import tempfile
import unittest
from pathlib import Path
from workflow.read_only import read_items
from workflow.parser import parse_notes
from workflow.store import WorkflowStore


class ReadOnlyTests(unittest.TestCase):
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
