"""Read-only follow-up and review report."""
from datetime import date


def build_report(items, today=None):
    today = today or date.today()
    review, overdue, upcoming, undated = [], [], [], []
    for item in items:
        if item["status"] == "review":
            review.append(item)
        elif item["status"] == "open":
            if not item["due"]:
                undated.append(item)
            elif date.fromisoformat(item["due"]) < today:
                overdue.append(item)
            else:
                upcoming.append(item)
    order = lambda item: (item["due"] or "9999-12-31", item["item_id"])
    return {"as_of": today.isoformat(), "review": sorted(review, key=order),
            "overdue": sorted(overdue, key=order), "upcoming": sorted(upcoming, key=order),
            "undated": sorted(undated, key=order)}
