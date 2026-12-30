"""Build a local, evidence-aware handoff without sending anything."""
from workflow.metrics import workflow_metrics
from workflow.report import build_report


def ready_for_handoff(row):
    return row["status"] == "open" and bool(row.get("owner")) and bool(row.get("due"))


def build_handoff(items, today, *, ready_only=False):
    rows = [row for row in items if not ready_only or ready_for_handoff(row)]
    report = build_report(rows, today)
    return {"schema_version": 1, "scope": "ready" if ready_only else "summary", "as_of": today.isoformat(), "metrics": workflow_metrics(rows),
            "review_ids": [x["item_id"] for x in report["review"]],
            "overdue_ids": [x["item_id"] for x in report["overdue"]],
            "items": [{key: row.get(key) for key in
                       ("item_id", "meeting_id", "kind", "title", "owner", "due", "status", "source_kind")}
                      for row in rows]}
