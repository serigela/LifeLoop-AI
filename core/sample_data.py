"""Load bundled, synthetic CSV examples for a repeatable local demo."""

from datetime import datetime
from pathlib import Path

import pandas as pd


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def load_transactions(now=None):
    rows = pd.read_csv(DATA_DIR / "transactions.csv")
    rows["timestamp"] = pd.to_datetime(rows.pop("date"), errors="raise")
    rows["amount"] = pd.to_numeric(rows["amount"], errors="raise")
    if not rows["amount"].map(lambda value: pd.notna(value) and abs(value) < float("inf")).all():
        raise ValueError("transaction amounts must be finite")
    return _rebase(rows, now)


def load_activities(now=None):
    rows = pd.read_csv(DATA_DIR / "calendar_events.csv")
    rows["timestamp"] = pd.to_datetime(rows.pop("date") + " " + rows.pop("time"))
    rows = rows.rename(columns={"event_type": "activity_type"})
    rows["duration_minutes"] = pd.to_numeric(rows["duration_minutes"], errors="raise")
    if not rows["duration_minutes"].map(lambda value: pd.notna(value) and 0 <= value < float("inf")).all():
        raise ValueError("activity duration must be finite and nonnegative")
    return _rebase(rows, now)


def _rebase(rows, now=None):
    """Keep sample spacing while moving its latest date to the demo date."""
    if rows.empty:
        raise ValueError("The bundled sample CSV is empty")
    if rows["timestamp"].isna().any():
        raise ValueError("sample timestamps cannot be missing")
    today = pd.Timestamp(now if now is not None else datetime.now()).normalize()
    offset = today - rows["timestamp"].max().normalize()
    rows["timestamp"] += offset
    return rows.sort_values("timestamp", kind="stable").reset_index(drop=True)
