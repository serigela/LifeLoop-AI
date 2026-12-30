"""A small local application layer shared by the browser demo and HTTP tests."""
from datetime import date
from hashlib import sha256
import json
import secrets
from workflow.candidates import validate_candidates
from workflow.demo_data import demo_meetings, proposal_example
from workflow.digest import reminder_digest
from workflow.metrics import workflow_metrics
from workflow.parser import parse_notes
from workflow.report import build_report
from workflow.query import filter_items
from workflow.handoff import build_handoff
from workflow.store import WorkflowStore


def extraction(payload):
    if not isinstance(payload, dict):
        raise ValueError("expected a JSON object")
    meeting = payload.get("meeting_id")
    notes = payload.get("notes")
    if not isinstance(meeting, str) or not meeting.strip() or len(meeting.strip()) > 200:
        raise ValueError("provide a meeting ID of 1–200 characters")
    if not isinstance(notes, str):
        raise ValueError("provide notes as text")
    if payload.get("mode", "tagged") == "proposals":
        return validate_candidates(meeting.strip(), notes, payload.get("candidates"))
    if payload.get("mode", "tagged") != "tagged":
        raise ValueError("unknown extraction mode")
    result = parse_notes(meeting, notes)
    return result.items, result.warnings


def preview_digest(items, warnings):
    canonical = json.dumps({"items": [item.to_dict() for item in items], "warnings": list(warnings)},
                           sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return sha256(canonical.encode()).hexdigest()


class DemoService:
    def __init__(self, path, *, today=None, disposable=False):
        self.path = path
        self.disposable = disposable
        self.today = today or date.today()
        # Initialize the database once before serving concurrent requests.
        with WorkflowStore(path):
            pass

    def check_ready(self):
        with WorkflowStore(self.path) as store:
            store.connection.execute("SELECT item_id FROM items LIMIT 1").fetchone()

    def seed(self):
        sample = demo_meetings(self.today)["existing"]
        items, _ = extraction(sample)
        with WorkflowStore(self.path) as store:
            return store.import_items(items)

    def sample(self):
        return demo_meetings(self.today)["incoming"]

    def proposal_sample(self):
        return proposal_example(self.today)

    def reset(self, payload):
        if not self.disposable:
            raise ValueError("Reset is available only in the disposable demo.")
        if payload.get("confirm") is not True:
            raise ValueError("Confirm reset to restore the synthetic starting state.")
        items, _ = extraction(demo_meetings(self.today)["existing"])
        with WorkflowStore(self.path) as store:
            count = store.replace_demo_items(items)
        return {"created": count}

    def snapshot(self):
        with WorkflowStore(self.path) as store:
            rows = store.list_items()
        return {"items": rows, "metrics": workflow_metrics(rows),
                "report": build_report(rows, self.today), "digest": reminder_digest(rows, self.today)}

    def export_items(self, search="", status=None, kind=None, meeting=None, owner=None):
        snapshot = self.snapshot()
        if status == "overdue":
            return filter_items(snapshot["report"]["overdue"], search=search, kind=kind, meeting=meeting, owner=owner)
        return filter_items(snapshot["items"], search=search, status=status, kind=kind, meeting=meeting, owner=owner)

    def handoff(self, *, ready_only=False, **filters):
        return build_handoff(self.export_items(**filters), self.today, ready_only=ready_only)

    def preview(self, payload):
        items, warnings = extraction(payload)
        return {"items": [item.to_dict() for item in items], "warnings": list(warnings),
                "preview_digest": preview_digest(items, warnings)}

    def commit(self, payload):
        items, warnings = extraction(payload)
        supplied = payload.get("preview_digest")
        if supplied is not None and (not isinstance(supplied, str) or not supplied.isascii() or
                not secrets.compare_digest(supplied, preview_digest(items, warnings))):
            raise ValueError("preview is stale; extract the notes again")
        selected = payload.get("selected_ids")
        if not isinstance(selected, list) or not selected or any(not isinstance(x, str) for x in selected):
            raise ValueError("select at least one preview item before importing")
        selected = set(selected)
        if not selected <= {item.item_id for item in items}:
            raise ValueError("preview is stale; extract the notes again")
        with WorkflowStore(self.path) as store:
            created, conflicts = store.import_with_conflicts(item for item in items if item.item_id in selected)
        return {"created": created, "duplicates": len(selected) - created, "conflict_ids": conflicts, "warnings": list(warnings) +
                (["Existing item evidence differs; original records were preserved."] if conflicts else [])}

    @staticmethod
    def item_id(payload):
        value = payload.get("item_id")
        if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("invalid work item identifier")
        return value

    def amend(self, payload):
        item_id = self.item_id(payload)
        due = payload.get("due")
        owner = payload.get("owner")
        if owner is not None and not isinstance(owner, str):
            raise ValueError("owner must be text")
        if due is not None and not isinstance(due, str):
            raise ValueError("deadline must be a date string")
        parsed = date.fromisoformat(due) if due else None
        if parsed and parsed.isoformat() != due:
            raise ValueError("deadline must use YYYY-MM-DD")
        with WorkflowStore(self.path) as store:
            changed = store.amend(item_id, payload.get("actor"), owner=owner or None, due=parsed, expected_revision=payload.get("expected_revision"))
        return {"changed": changed}

    def transition(self, payload):
        action = payload.get("action")
        if not isinstance(action, str):
            raise ValueError("invalid action")
        with WorkflowStore(self.path) as store:
            store.transition(self.item_id(payload), action, payload.get("actor"), expected_revision=payload.get("expected_revision"))
        return {"action": action}

    def audit(self, item_id):
        with WorkflowStore(self.path) as store:
            return store.audit_log(item_id)
