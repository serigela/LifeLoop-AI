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
            with self.assertRaises(ValueError):
                store.transition(missing["item_id"], "approve", "A")
            store.amend(missing["item_id"], "A", owner="A", due=date(2027, 1, 3))
            store.transition(missing["item_id"], "approve", "A")
            self.assertEqual(len(build_report(store.list_items(), date(2027, 1, 2))["upcoming"]), 2)

    def test_amend_keeps_identity_and_source_evidence(self):
        item = parse_notes("m", "TASK: Follow up").items[0]
        with WorkflowStore(":memory:") as store:
            store.import_items([item])
            self.assertTrue(store.amend(item.item_id, "Reviewer", owner="Alex", due=date(2027, 1, 23)))
            self.assertFalse(store.amend(item.item_id, "Reviewer", owner="Alex"))
            row = store.list_items()[0]
            self.assertEqual(row["item_id"], item.item_id)
            self.assertEqual(row["evidence"], item.evidence)
            self.assertEqual(row["due"], "2027-01-23")
            self.assertEqual(row["status"], "review")
            self.assertEqual(store.import_items([item]), 0)
            self.assertTrue(store.audit_log(item.item_id)[-1]["action"].startswith("amend:"))
            store.transition(item.item_id, "reject", "Reviewer")
            with self.assertRaises(ValueError):
                store.amend(item.item_id, "Reviewer", owner="New")
