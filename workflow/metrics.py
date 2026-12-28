"""Small, deterministic operational metrics for a workflow snapshot."""
from collections import Counter


def workflow_metrics(items):
    items = list(items)
    status = Counter(item["status"] for item in items)
    unresolved = [item for item in items if item["status"] in {"review", "open"}]
    return {"total": len(items), "status_counts": {key: status[key] for key in
            ("review", "open", "completed", "rejected")},
            "unresolved": len(unresolved),
            "missing_owner": sum(not item["owner"] for item in unresolved),
            "missing_deadline": sum(not item["due"] for item in unresolved),
            "pending_decisions": sum(item["kind"] == "decision" and item["status"] == "review"
                                     for item in items)}
