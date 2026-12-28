"""Build a reminder preview; never sends messages."""
from collections import defaultdict
from workflow.report import build_report


def reminder_digest(items, today=None):
    report = build_report(items, today)
    owners = defaultdict(lambda: {"overdue": [], "due_soon": []})
    for key, group in (("overdue", report["overdue"]), ("due_soon", report["next_seven_days"])):
        for item in group:
            owners[item["owner"] or "Unassigned"][key].append(
                {"item_id": item["item_id"], "title": item["title"], "due": item["due"]})
    return {"as_of": report["as_of"], "owners": dict(sorted(owners.items())),
            "review_queue": [{"item_id": x["item_id"], "title": x["title"]} for x in report["review"]]}
