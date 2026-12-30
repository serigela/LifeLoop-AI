from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from workflow.parser import parse_notes
from workflow.store import WorkflowStore


class ProvenanceTests(unittest.TestCase):
    def test_exact_retry_vs_changed_evidence(self):
        item = parse_notes("m", "TASK: Verify").items[0]
        with TemporaryDirectory() as folder, WorkflowStore(Path(folder) / "items.db") as store:
            self.assertEqual(store.import_with_conflicts([item]), (1, []))
            self.assertEqual(store.import_with_conflicts([item]), (0, []))
            self.assertEqual(store.import_with_conflicts([replace(item, evidence="different")]), (0, [item.item_id]))
            self.assertEqual(store.list_items()[0]["evidence"], item.evidence)
            self.assertEqual(len(store.audit_log(item.item_id)), 1)
