import errno
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from demo_server import open_server
from workflow.demo_service import DemoService
from workflow.store import WorkflowStore


class RehearsalTests(unittest.TestCase):
    def test_disposable_reset_is_repeatable_and_removes_only_demo_records(self):
        with TemporaryDirectory() as directory:
            service = DemoService(Path(directory) / "temp.sqlite3", today=date(2027, 1, 15), disposable=True)
            service.seed()
            sample = service.sample()
            ids = [x["item_id"] for x in service.preview(sample)["items"]]
            self.assertEqual(service.commit({**sample, "selected_ids": ids[:2]})["created"], 2)
            self.assertEqual(len(service.snapshot()["items"]), 6)
            with self.assertRaises(ValueError):
                service.reset({"confirm": False})
            self.assertEqual(len(service.snapshot()["items"]), 6)
            for _ in range(2):
                self.assertEqual(service.reset({"confirm": True})["created"], 4)
                self.assertEqual(len(service.snapshot()["items"]), 4)
                self.assertFalse(service.audit(ids[0]))

    def test_persistent_database_cannot_be_reset(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "persistent.sqlite3"
            service = DemoService(path)
            service.seed()
            with self.assertRaises(ValueError):
                service.reset({"confirm": True})
            self.assertEqual(len(service.snapshot()["items"]), 4)

    def test_default_port_falls_back_only_when_occupied(self):
        with patch("demo_server.DemoHTTPServer", side_effect=[OSError(errno.EADDRINUSE, "busy"), "fallback"]) as mock:
            self.assertEqual(open_server(None, object()), "fallback")
            self.assertEqual([x.args[0] for x in mock.call_args_list], [8765, 0])
        with patch("demo_server.DemoHTTPServer", side_effect=OSError(errno.EADDRINUSE, "busy")):
            with self.assertRaises(OSError):
                open_server(8765, object())
        with self.assertRaises(ValueError):
            open_server(99999, object())

    def test_store_reset_rollback_on_bad_fixture(self):
        with TemporaryDirectory() as directory:
            service = DemoService(Path(directory) / "demo.sqlite3")
            service.seed()
            with WorkflowStore(service.path) as store:
                with self.assertRaises(AttributeError):
                    store.replace_demo_items([object()])
                self.assertEqual(len(store.list_items()), 4)

    def test_offline_proposals_preserve_human_verification(self):
        with TemporaryDirectory() as directory:
            service = DemoService(Path(directory) / "demo.sqlite3", today=date(2027, 1, 15))
            sample = service.proposal_sample()
            preview = service.preview(sample)
            self.assertEqual(len(preview["items"]), 2)
            self.assertTrue(all(x["review_reasons"] for x in preview["items"]))
            self.assertEqual(service.commit({**sample, "selected_ids": [x["item_id"] for x in preview["items"]]})["created"], 2)
            self.assertTrue(all(x["status"] == "review" for x in service.snapshot()["items"]))
