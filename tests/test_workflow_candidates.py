import unittest
from workflow.candidates import validate_candidates
from workflow.store import WorkflowStore


class CandidateTests(unittest.TestCase):
    def test_grounded_candidates_always_need_review(self):
        notes = "Alex will collect quotes by 2027-01-23."
        good = {"kind": "task", "title": "collect quotes", "owner": "Alex",
                "due": "2027-01-23", "evidence": notes}
        fake = {**good, "due": "2027-01-24"}
        items, warnings = validate_candidates("m", notes, [good, fake, good])
        self.assertEqual(len(items), 1)
        self.assertEqual(len(warnings), 2)
        self.assertIn("duplicate", warnings[1])
        with WorkflowStore(":memory:") as store:
            store.import_items(items)
            self.assertEqual(store.list_items()[0]["status"], "review")

    def test_rejects_fabricated_evidence_and_unknown_kind(self):
        items, warnings = validate_candidates("m", "notes", [
            {"kind": "task", "title": "made up", "evidence": "made up"},
            {"kind": [], "title": "notes", "evidence": "notes"}])
        self.assertFalse(items)
        self.assertEqual(len(warnings), 2)
