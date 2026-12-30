import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from datetime import date
import unittest

from demo_server import DemoHTTPServer
from workflow.demo_service import DemoService


class DemoHTTPTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.service = DemoService(Path(self.directory.name) / "demo.sqlite3", today=date(2027, 1, 15))
        self.assertEqual(self.service.seed(), 4)
        self.server = DemoHTTPServer(0, self.service)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.session = self.request("GET", "/api/session")[1]

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, path, payload=None, extra=None):
        headers = {}
        if payload is not None:
            payload = json.dumps(payload)
            headers = {"Content-Type": "application/json", "Origin": "http://" + self.host,
                       "X-Demo-Token": self.server.token}
        headers.update(extra or {})
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            connection.request(method, path, body=payload, headers=headers)
            response = connection.getresponse()
            body = response.read()
            return response.status, json.loads(body) if "json" in response.getheader("Content-Type") else body
        finally:
            connection.close()

    def test_csv_export_respects_queue_filters(self):
        import csv, io
        status, content = self.request("GET", "/api/export?status=review")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(content.decode())))
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(row["status"] == "review" for row in rows))
        self.assertEqual(self.request("GET", "/api/export?status=unknown")[0], 400)

    def test_audit_download_is_scoped_to_item(self):
        item = self.request("GET", "/api/state")[1]["items"][0]
        status, data = self.request("GET", "/api/audit/export?item_id=" + item["item_id"])
        self.assertEqual(status, 200)
        self.assertIn(item["item_id"].encode(), data)
        self.assertEqual(self.request("GET", "/api/audit/export?item_id=bad")[0], 400)

    def test_filtered_handoff_is_read_only(self):
        status, result = self.request("GET", "/api/handoff?status=review")
        self.assertEqual(status, 200)
        self.assertEqual(result["metrics"]["total"], 2)
        self.assertTrue(all("evidence" not in row for row in result["items"]))
        self.assertEqual(len(self.request("GET", "/api/state")[1]["items"]), 4)

    def test_export_combines_meeting_owner_and_kind(self):
        import csv, io
        status, data = self.request("GET", "/api/export?meeting=operations-check-in&owner=Alex&kind=task")
        self.assertEqual(status, 200)
        rows = list(csv.DictReader(io.StringIO(data.decode())))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["owner"], "Alex")
        self.assertEqual(self.request("GET", "/api/export?kind=bad")[0], 400)

    def test_health_is_read_only_and_reports_persistence(self):
        self.assertEqual(self.request("GET", "/api/health"), (200, {"status": "ready", "mode": "persistent"}))
        self.assertEqual(len(self.request("GET", "/api/state")[1]["items"]), 4)

    def test_complete_http_workflow(self):
        status, page = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Capture meeting", page)
        self.assertEqual(self.request("GET", "/app.js")[0], 200)
        sample = self.session["sample"]
        preview = self.request("POST", "/api/preview", sample)[1]
        self.assertEqual(len(preview["items"]), 4)
        self.assertEqual(len(self.request("GET", "/api/state")[1]["items"]), 4)
        selected = [item["item_id"] for item in preview["items"]]
        payload = {**sample, "selected_ids": selected}
        self.assertEqual(self.request("POST", "/api/import", payload)[1]["created"], 4)
        self.assertEqual(self.request("POST", "/api/import", payload)[1]["duplicates"], 4)
        item = next(x for x in preview["items"] if not x["owner"])
        action = {"item_id": item["item_id"], "actor": "Reviewer", "action": "approve"}
        self.assertEqual(self.request("POST", "/api/transition", action)[0], 400)
        self.assertEqual(self.request("POST", "/api/amend", {"item_id": item["item_id"], "actor": "Reviewer",
                                                            "owner": "Alex", "due": "2027-01-18"})[0], 200)
        self.assertEqual(self.request("POST", "/api/transition", action)[0], 200)
        self.assertEqual(self.request("POST", "/api/transition", {**action, "action": "complete"})[0], 200)
        audit = self.request("GET", "/api/audit?item_id=" + item["item_id"])[1]["audit"]
        self.assertEqual([x["action"].split(":")[0] for x in audit],
                         ["imported", "amend", "approve", "complete"])
        self.assertEqual(self.request("GET", "/api/state")[1]["metrics"]["status_counts"]["completed"], 1)
        self.assertIn(b"Schedule supplier follow-up", self.request("GET", "/api/export")[1])

    def test_local_origin_token_and_stale_selection(self):
        sample = self.session["sample"]
        self.assertEqual(self.request("POST", "/api/import", sample, {"Origin": "https://foreign.example"})[0], 403)
        self.assertEqual(self.request("POST", "/api/preview", sample, {"X-Demo-Token": "wrong"})[0], 403)
        self.assertEqual(self.request("GET", "/api/state", extra={"Host": "foreign.example"})[0], 403)
        self.assertEqual(self.request("POST", "/api/import", {**sample, "selected_ids": ["unknown"]})[0], 400)
        self.assertEqual(len(self.request("GET", "/api/state")[1]["items"]), 4)
        self.assertEqual(self.request("GET", "/../README.md")[0], 404)

    def test_proposal_import_persists_review_source(self):
        notes = "Alex will request quotes."
        payload = {"meeting_id": "unstructured", "notes": notes, "mode": "proposals", "candidates": [
            {"title": "request quotes", "kind": "task", "owner": "Alex", "due": None, "evidence": notes}]}
        result = self.request("POST", "/api/preview", payload)[1]
        item_id = result["items"][0]["item_id"]
        self.assertEqual(self.request("POST", "/api/import", {**payload, "selected_ids": [item_id]})[0], 200)
        row = next(x for x in self.request("GET", "/api/state")[1]["items"] if x["item_id"] == item_id)
        self.assertEqual(row["source_kind"], "proposal")
        self.assertEqual(row["status"], "review")

    def test_persistent_http_reset_is_rejected(self):
        self.assertFalse(self.session["can_reset"])
        self.assertEqual(self.request("POST", "/api/reset", {"confirm": True})[0], 400)
        self.assertEqual(len(self.request("GET", "/api/state")[1]["items"]), 4)

    def test_preview_digest_detects_changed_source_with_same_item_identity(self):
        original = {"meeting_id": "digest", "notes": "TASK: Review quote"}
        preview = self.request("POST", "/api/preview", original)[1]
        payload = {**original, "selected_ids": [preview["items"][0]["item_id"]],
                   "preview_digest": preview["preview_digest"]}
        self.assertEqual(self.request("POST", "/api/import", {**payload, "notes": "- TASK: Review quote"})[0], 400)
        self.assertEqual(self.request("POST", "/api/import", payload)[1]["created"], 1)

    def test_stale_revision_is_rejected_without_second_audit(self):
        item=next(x for x in self.request("GET","/api/state")[1]["items"] if x["status"]=="review")
        payload={"item_id":item["item_id"],"actor":"Reviewer","owner":"Alex","expected_revision":item["revision"]}
        if item["owner"] == "Alex": payload["owner"]="Taylor"
        self.assertEqual(self.request("POST","/api/amend",payload)[0],200)
        self.assertEqual(self.request("POST","/api/amend",{**payload,"owner":"Jordan"})[0],400)
        self.assertEqual(len(self.service.audit(item["item_id"])),2)

    def test_mutation_validates_identifier_actor_and_iso_date(self):
        row = self.request("GET", "/api/state")[1]["items"][0]
        base = {"item_id": row["item_id"], "actor": "Demo reviewer", "owner": "Alex"}
        for patch in ({"item_id": []}, {"actor": "x" * 201}, {"due": "20270115"}):
            self.assertEqual(self.request("POST", "/api/amend", {**base, **patch})[0], 400)
        self.assertEqual(len(self.request("GET", "/api/audit?item_id=" + row["item_id"])[1]["audit"]), 1)

    def test_invalid_http_framing_is_rejected(self):
        for headers in ({"Content-Length": "-1"}, {"Content-Length": "9999999"}, {"Transfer-Encoding": "chunked"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request("POST", "/api/preview", self.session["sample"], headers)[0], 400)
        self.assertEqual(self.request("POST", "/api/preview", self.session["sample"])[0], 200)

    def test_invalid_input_returns_reason_and_recovers(self):
        status, result = self.request("POST", "/api/preview", {"meeting_id": "", "notes": "example"})
        self.assertEqual(status, 400)
        self.assertIn("meeting ID", result["error"])
        self.assertEqual(self.request("POST", "/api/preview", self.session["sample"])[0], 200)
        self.assertEqual(self.request("POST", "/api/preview", self.session["sample"], {"X-Demo-Token": "caf\u00e9"})[0], 403)

    def test_amend_rejects_false_and_numeric_metadata(self):
        item = self.service.snapshot()["items"][0]
        for bad in (False, 0, []):
            for field in ("owner", "due"):
                status, _ = self.request("POST", "/api/amend",
                    {"item_id": item["item_id"], "actor": "Tester", "owner": "Sam", field: bad})
                self.assertEqual(status, 400)

    def test_ready_handoff_filters_and_does_not_mutate(self):
        before = self.service.snapshot()
        status, result = self.request("GET", "/api/handoff?scope=ready")
        self.assertEqual(status, 200)
        self.assertEqual(result["scope"], "ready")
        self.assertTrue(result["items"])
        self.assertTrue(all(x["status"] == "open" and x["owner"] and x["due"] for x in result["items"]))
        self.assertEqual(self.request("GET", "/api/handoff?scope=unknown")[0], 400)
        self.assertEqual(before, self.service.snapshot())
