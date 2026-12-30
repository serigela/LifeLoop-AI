import unittest
from datetime import date
from workflow.handoff import build_handoff


class HandoffTests(unittest.TestCase):
    def test_handoff_omits_raw_notes_and_preserves_review_status(self):
        row = {"item_id": "a", "meeting_id": "m", "kind": "task", "title": "Call vendor",
               "owner": None, "due": None, "status": "review", "source_kind": "proposal",
               "evidence": "private note"}
        result = build_handoff([row], date(2027, 1, 15))
        self.assertEqual(result["review_ids"], ["a"])
        self.assertEqual(result["metrics"]["total"], 1)
        self.assertNotIn("evidence", result["items"][0])
        self.assertEqual(result["items"][0]["source_kind"], "proposal")

    def test_ready_scope_excludes_pending_closed_and_incomplete_items(self):
        row = {"item_id":"a", "meeting_id":"m", "kind":"task", "title":"Verify",
               "owner":"Alex", "due":"2027-01-15", "status":"open"}
        rows = [row, dict(row,item_id="b",status="review"), dict(row,item_id="c",status="completed"),
                dict(row,item_id="d",owner=None)]
        result = build_handoff(rows, date(2027,1,15), ready_only=True)
        self.assertEqual(result["scope"], "ready")
        self.assertEqual([x["item_id"] for x in result["items"]], ["a"])
