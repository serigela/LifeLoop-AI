"""Read-only view of the local CLI-managed workflow database."""
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import streamlit as st

from workflow.digest import reminder_digest
from workflow.export import export_csv
from workflow.metrics import workflow_metrics
from workflow.query import filter_items
from workflow.read_only import read_items
from workflow.report import build_report

st.set_page_config(page_title="Workflow review", layout="wide")
st.title("Workflow review")
st.caption("Read-only local snapshot. Import or amend tasks using workflow_cli.py.")
try:
    items = read_items(ROOT / "workflow.sqlite3")
except (OSError, sqlite3.Error):
    st.info("No readable workflow database. Run the example import from the repository root first.")
    st.stop()
metrics = workflow_metrics(items)
report = build_report(items)
for column, (label, value) in zip(st.columns(4), [
        ("Open", metrics["status_counts"]["open"]), ("Needs review", len(report["review"])),
        ("Overdue", len(report["overdue"])), ("Completed", metrics["status_counts"]["completed"])]):
    column.metric(label, value)
search = st.text_input("Search title, owner, or notes")
status = st.selectbox("Status", ["All", "review", "open", "completed", "rejected"])
filtered = filter_items(items, search=search, status=None if status == "All" else status)
st.dataframe(filtered, hide_index=True, use_container_width=True)
st.download_button("Export filtered CSV", export_csv(filtered), file_name="workflow.csv", mime="text/csv")
st.download_button("Download reminder preview", json.dumps(reminder_digest(items), indent=2),
                   file_name="reminders.json", mime="application/json")
