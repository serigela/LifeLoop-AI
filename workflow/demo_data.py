"""Synthetic, relative-date fixtures for a reproducible interview demo."""
from datetime import date, timedelta


def demo_meetings(today=None):
    today = today or date.today()
    on = lambda offset: (today + timedelta(days=offset)).isoformat()
    existing = "\n".join([
        f"TASK: Collect packaging quotes | owner=Alex | due={on(-2)}",
        f"TASK: Confirm inventory counts | owner=Taylor | due={on(0)}",
        f"DECISION: Approve revised delivery plan | owner=Jordan | due={on(2)}",
        "TASK: Follow up with supplier",
    ])
    incoming = "\n".join([
        f"TASK: Request updated vendor proposal | owner=Alex | due={on(1)}",
        f"TASK: Compare shipping options | owner=Taylor | due={on(3)}",
        f"DECISION: Select preferred vendor | owner=Jordan | due={on(5)}",
        "TASK: Schedule supplier follow-up",
        "Discussion: budget depends on final proposal.",
    ])
    return {"existing": {"meeting_id": "operations-check-in", "notes": existing},
            "incoming": {"meeting_id": "vendor-planning", "notes": incoming}}
