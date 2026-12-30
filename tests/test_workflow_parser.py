import unittest

from workflow.parser import parse_notes


class ParserTests(unittest.TestCase):
    def test_explicit_fields_and_evidence(self):
        result = parse_notes("m1", "- TASK: Prepare brief | owner=Alex | due=2027-01-05")
        item = result.items[0]
        self.assertEqual(item.owner, "Alex")
        self.assertEqual(item.due.isoformat(), "2027-01-05")
        self.assertIn("Prepare brief", item.evidence)
        self.assertEqual(item.review_reasons, ())

    def test_missing_fields_and_decisions_flagged(self):
        result = parse_notes("m1", "TASK: Follow up\nDECISION: Select vendor | owner=Alex")
        self.assertEqual(len(result.items[0].review_reasons), 2)
        self.assertIn("decision requires approval", result.items[1].review_reasons)

    def test_ambiguous_and_malformed_not_silently_imported(self):
        result = parse_notes("m1", "Maybe order supplies\nTASK: Order | due=next Friday\nTASK: X | owner=A | owner=B")
        self.assertEqual(result.items, ())
        self.assertEqual(len(result.warnings), 3)

    def test_duplicate_ids_and_meeting_scope(self):
        notes = "TASK: Follow up\nTASK: Follow up"
        first = parse_notes("m1", notes)
        second = parse_notes("m2", notes)
        self.assertEqual(len(first.items), 1)
        self.assertIn("duplicate", first.warnings[0])
        self.assertNotEqual(first.items[0].item_id, second.items[0].item_id)

    def test_numbered_action_items_bullets_and_bom(self):
        result = parse_notes("meeting", "\ufeff1. ACTION ITEM: Review quote | owner=A\n• TASK: Follow up")
        self.assertEqual([item.kind for item in result.items], ["task", "task"])
        self.assertEqual(result.warnings, ())

    def test_overlong_fields_are_flagged(self):
        result = parse_notes("meeting", "TASK: " + "a" * 1001)
        self.assertEqual(result.items, ())
        self.assertEqual(len(result.warnings), 1)
