import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from workflow.demo_service import DemoService


class WorkflowConcurrencyTests(unittest.TestCase):
    def test_concurrent_imports_create_exactly_one_record_and_audit(self):
        with TemporaryDirectory() as directory:
            service = DemoService(Path(directory) / "workflow.sqlite3")
            sample = {"meeting_id": "concurrent", "notes": "TASK: Review quotes"}
            preview = service.preview(sample)
            item_id = preview["items"][0]["item_id"]
            request = {**sample, "selected_ids": [item_id], "preview_digest": preview["preview_digest"]}
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(service.commit, [request] * 8))
            self.assertEqual(sum(r["created"] for r in results), 1)
            self.assertEqual(sum(r["duplicates"] for r in results), 7)
            self.assertEqual(len(service.audit(item_id)), 1)

    def test_stale_revision_prevents_overwriting_an_amendment(self):
        from workflow.store import WorkflowStore
        from workflow.parser import parse_notes
        with TemporaryDirectory() as folder:
            with WorkflowStore(Path(folder) / "revision.sqlite3") as store:
                item = parse_notes("m", "TASK: Review").items[0]
                store.import_items([item])
                revision=store.list_items()[0]["revision"]
                store.amend(item.item_id, "First", owner="Alex", expected_revision=revision)
                with self.assertRaisesRegex(ValueError, "changed since inspection"):
                    store.amend(item.item_id, "Second", owner="Taylor", expected_revision=revision)
                self.assertEqual(store.list_items()[0]["owner"], "Alex")
                self.assertEqual(len(store.audit_log(item.item_id)), 2)

    def test_competing_approvals_cannot_create_duplicate_audit_events(self):
        with TemporaryDirectory() as directory:
            service = DemoService(Path(directory) / "workflow.sqlite3")
            sample = {"meeting_id": "concurrent", "notes": "DECISION: Choose vendor | owner=Alex | due=2027-01-15"}
            item_id = service.preview(sample)["items"][0]["item_id"]
            service.commit({**sample, "selected_ids": [item_id]})
            def approve(actor):
                try:
                    service.transition({"item_id": item_id, "actor": actor, "action": "approve"})
                    return True
                except ValueError:
                    return False
            with ThreadPoolExecutor(max_workers=4) as pool:
                outcomes = list(pool.map(approve, ["A", "B", "C", "D"]))
            self.assertEqual(sum(outcomes), 1)
            self.assertEqual([x["action"] for x in service.audit(item_id)], ["imported", "approve"])
