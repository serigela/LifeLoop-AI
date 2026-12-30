import csv
import io
import unittest
from workflow.query import filter_items
from workflow.export import export_csv


class QueryExportTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"item_id": "b", "meeting_id": "m", "kind": "task", "title": "=FORMULA()",
             "owner": "Alex", "evidence": "follow up quote", "status": "open", "due": None},
            {"item_id": "a", "meeting_id": "m", "kind": "decision", "title": "Vendor",
             "owner": "Jen", "evidence": "quote", "status": "review", "due": "2027-01-01"}]

    def test_search_and_filters(self):
        self.assertEqual(filter_items(self.rows, search="quote ALEX", status="open"), [self.rows[0]])
        self.assertEqual(filter_items(self.rows, kind="decision"), [self.rows[1]])
        with self.assertRaises(ValueError):
            filter_items(self.rows, status="invalid")

    def test_formula_injection_after_invisible_prefixes(self):
        from workflow.export import safe_cell
        for value in ("\ufeff=1+1", " \u200b@SUM(A1)", "\u00a0\ufeff\u2003=1+1", "\t+42", "\r-1"):
            self.assertEqual(safe_cell(value), "'" + value)
        self.assertEqual(safe_cell("ordinary text"), "ordinary text")

    def test_formula_injection_neutralized(self):
        rows = list(csv.DictReader(io.StringIO(export_csv(self.rows))))
        self.assertEqual(rows[0]["title"], "'=FORMULA()")
        self.assertEqual(rows[0]["due"], "")
        self.assertIn("source_kind", rows[0])
