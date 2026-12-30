"""Dependency-free presentation rehearsal using a real local HTTP server."""
import http.client
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from demo_server import DemoHTTPServer
from workflow.demo_service import DemoService


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def run():
    with TemporaryDirectory(prefix="lifeloop-preflight-") as directory:
        service = DemoService(Path(directory) / "test.sqlite3", disposable=True)
        check(service.seed() == 4, "Synthetic seed did not create four records.")
        with DemoHTTPServer(0, service) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            host = f"127.0.0.1:{server.server_port}"

            def ask(path, payload=None):
                headers = {}
                if payload is not None:
                    headers = {"Content-Type": "application/json", "Origin": "http://" + host,
                               "X-Demo-Token": server.token}
                with_connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                try:
                    with_connection.request("GET" if payload is None else "POST", path,
                                            body=None if payload is None else json.dumps(payload), headers=headers)
                    response = with_connection.getresponse()
                    body = response.read()
                    check(response.status == 200, f"{path} returned HTTP {response.status}")
                    return json.loads(body) if "json" in response.getheader("Content-Type") else body
                finally:
                    with_connection.close()
            try:
                for path in ("/", "/styles.css", "/app.js"):
                    check(len(ask(path)) > 100, f"Missing asset: {path}")
                check(ask("/api/health") == {"status": "ready", "mode": "disposable"}, "SQLite readiness failed.")
                session = ask("/api/session")
                check(session["can_reset"], "Demo reset unavailable.")
                sample = session["sample"]
                preview = ask("/api/preview", sample)
                check(len(preview["items"]) == 4 and preview["warnings"], "Unexpected extraction result.")
                ids = [item["item_id"] for item in preview["items"]]
                payload = {**sample, "selected_ids": ids}
                check(ask("/api/import", payload)["created"] == 4, "Import did not create expected records.")
                check(ask("/api/import", payload)["duplicates"] == 4, "Duplicate import not detected.")
                item = next(x for x in preview["items"] if not x["owner"])
                id_ = item["item_id"]
                due = next(x["due"] for x in preview["items"] if x["due"])
                ask("/api/amend", {"item_id": id_, "actor": "Preflight", "owner": "Alex", "due": due})
                for action in ("approve", "complete"):
                    ask("/api/transition", {"item_id": id_, "actor": "Preflight", "action": action})
                check(ask("/api/state")["metrics"]["status_counts"]["completed"] == 1, "Completion not recorded.")
                check(len(ask("/api/audit?item_id=" + id_)["audit"]) == 4, "Audit trail incomplete.")
                check(b"amend:" in ask("/api/audit/export?item_id=" + id_), "Audit download incomplete.")
                handoff=ask("/api/handoff?status=completed")
                check(handoff["metrics"]["total"] == 1 and "evidence" not in handoff["items"][0], "Handoff scope failed.")
                ready=ask("/api/handoff?scope=ready")
                check(ready["scope"] == "ready" and ready["items"] and all(x["status"]=="open" and x["owner"] and x["due"] for x in ready["items"]), "Ready handoff failed.")
                check(b"Schedule supplier follow-up" in ask("/api/export"), "Missing CSV record.")
                proposal = session["proposal_sample"]
                grounded = ask("/api/preview", proposal)
                check(len(grounded["items"]) == 2 and all(x["review_reasons"] for x in grounded["items"]), "Proposal validation failed.")
                old_revisions={x["item_id"]:x["revision"] for x in ask("/api/state")["items"]}
                check(ask("/api/reset", {"confirm": True})["created"] == 4, "Demo reset failed.")
                restored=ask("/api/state")["items"]
                check(len(restored) == 4, "Reset did not restore the starting state.")
                check(all(x["revision"] > old_revisions[x["item_id"]] for x in restored), "Reset reused stale revisions.")
            finally:
                server.shutdown()
                thread.join(timeout=2)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print(f"PRE-FLIGHT FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
    print("PRE-FLIGHT PASSED — assets, extraction, import, duplicate detection, corrections, approval, completion, audit, CSV, proposals and reset.")
    print("Start the demo: python3 demo_server.py   (open the URL printed in the terminal)")
