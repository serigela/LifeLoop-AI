import tempfile
import unittest
from datetime import date
from pathlib import Path

from workflow.parser import parse_notes
from workflow.report import build_report
from workflow.store import WorkflowStore


class StoreTests(unittest.TestCase):
    def test_import_replay_review_and_persistence(self):
        notes = parse_notes("demo", "DECISION: Approve vendor | owner=Jen | due=2027-01-01")
        item = notes.items[0]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.sqlite3"
            with WorkflowStore(path) as store:
                self.assertEqual(store.import_items(notes.items), 1)
                self.assertEqual(store.import_items(notes.items), 0)
                with self.assertRaises(ValueError):
                    store.transition(item.item_id, "complete", "Jen")
                store.transition(item.item_id, "approve", "Jen")
                self.assertEqual(store.import_items(notes.items), 0)
            with WorkflowStore(path) as store:
                self.assertEqual(store.list_items()[0]["status"], "open")
                self.assertEqual([a["action"] for a in store.audit_log(item.item_id)],
                                 ["imported", "approve"])
                store.transition(item.item_id, "complete", "Jen")
                self.assertEqual(store.list_items()[0]["status"], "completed")

    def test_followups_and_review_categories(self):
        notes = parse_notes("demo", "\n".join([
            "TASK: Late | owner=A | due=2027-01-01",
            "TASK: Future | owner=B | due=2027-01-03",
            "TASK: Missing",
            "DECISION: Approve | owner=A | due=2027-01-01"]))
        with WorkflowStore(":memory:") as store:
            store.import_items(notes.items)
            report = build_report(store.list_items(), date(2027, 1, 2))
            self.assertEqual(len(report["overdue"]), 1)
            self.assertEqual(len(report["upcoming"]), 1)
            self.assertEqual(len(report["review"]), 2)
            missing = next(item for item in report["review"] if item["title"] == "Missing")
            store.transition(missing["item_id"], "approve", "A")
            self.assertEqual(len(build_report(store.list_items())["undated"]), 1)
