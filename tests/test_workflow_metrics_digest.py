import unittest
from datetime import date
from workflow.digest import reminder_digest
from workflow.metrics import workflow_metrics
from workflow.report import build_report


class MetricsDigestTests(unittest.TestCase):
    def test_due_windows_and_review_separation(self):
        def row(id_, status, due, owner="A", kind="task"):
            return {"item_id": id_, "title": id_, "status": status, "due": due, "owner": owner, "kind": kind}
        items = [row("late", "open", "2027-01-01"),
                 row("today", "open", "2027-01-02"),
                 row("future", "open", "2027-01-12"),
                 row("decision", "review", None, None, "decision"),
                 row("done", "completed", "2027-01-01")]
        report = build_report(items, date(2027, 1, 2))
        self.assertEqual([x["item_id"] for x in report["due_today"]], ["today"])
        digest = reminder_digest(items, date(2027, 1, 2))
        self.assertEqual([x["item_id"] for x in digest["owners"]["A"]["due_soon"]], ["today"])
        self.assertEqual(digest["review_queue"][0]["item_id"], "decision")
        self.assertEqual(workflow_metrics(items)["pending_decisions"], 1)
        self.assertEqual(workflow_metrics(items)["unresolved"], 4)
