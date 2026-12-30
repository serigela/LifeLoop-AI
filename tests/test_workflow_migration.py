"""Ensure legacy databases migrate without losing workflow records."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from workflow.parser import parse_notes
from workflow.store import WorkflowStore


class MigrationTests(unittest.TestCase):
    def test_legacy_records_and_audit_survive_upgrade(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "legacy.sqlite3"
            with closing(sqlite3.connect(path)) as conn:
                conn.executescript("""
                    CREATE TABLE items (
                        item_id TEXT PRIMARY KEY, meeting_id TEXT NOT NULL,
                        kind TEXT NOT NULL, title TEXT NOT NULL, evidence TEXT NOT NULL,
                        owner TEXT, due TEXT, status TEXT NOT NULL
                    );
                    CREATE TABLE audit (
                        id INTEGER PRIMARY KEY, item_id TEXT NOT NULL REFERENCES items(item_id),
                        action TEXT NOT NULL, actor TEXT NOT NULL, timestamp TEXT NOT NULL
                    );
                    INSERT INTO items VALUES ('old', 'm', 'task', 'Existing', 'Original note',
                        'Alex', '2027-01-15', 'completed');
                    INSERT INTO audit VALUES (1, 'old', 'complete', 'Reviewer', '2027-01-15T00:00:00');
                """)
            for _ in range(2):
                with WorkflowStore(path) as store:
                    row = next(item for item in store.list_items() if item["item_id"] == "old")
                    self.assertEqual(row["source_kind"], "legacy")
                    self.assertEqual(row["status"], "completed")
                    self.assertEqual(store.audit_log("old")[0]["action"], "complete")
                    store.import_items(parse_notes("new", "TASK: New").items)
                    self.assertEqual(len(store.list_items()), 2)

    def test_reset_never_reuses_a_stale_revision(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "demo.sqlite3"
            items = parse_notes("m", "TASK: Verify").items
            with WorkflowStore(path) as store:
                store.import_items(items)
                old = store.list_items()[0]
                for _ in range(3):
                    store.replace_demo_items(items)
                current = store.list_items()[0]
                self.assertGreater(current["revision"], old["revision"])
                with self.assertRaisesRegex(ValueError, "changed since inspection"):
                    store.amend(old["item_id"], "Tester", owner="Sam", expected_revision=old["revision"])
