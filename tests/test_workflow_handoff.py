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
