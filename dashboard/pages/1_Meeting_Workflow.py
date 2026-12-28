"""Local, read-only meeting extraction demo."""
from pathlib import Path
import sys
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import streamlit as st
from workflow.parser import parse_notes
from workflow.export import export_csv

st.set_page_config(page_title="Meeting workflow", layout="wide")
st.title("Meeting workflow")
st.caption("Local preview only. No external API calls or automatic task creation.")
sample_path = Path(__file__).resolve().parents[2] / "data/meeting_notes_example.txt"
meeting_id = st.text_input("Meeting ID", "example-operations")
notes = st.text_area("Meeting notes", sample_path.read_text(encoding="utf-8"), height=230,
                     help="Use TASK: or DECISION: followed by title | owner=Name | due=YYYY-MM-DD.")
try:
    result = parse_notes(meeting_id, notes)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

rows = [item.to_dict() for item in result.items]
review = [row for row in rows if row["review_reasons"]]
task_columns = ["kind", "title", "owner", "due", "evidence"]
left, right = st.columns(2)
left.metric("Extracted items", len(rows))
right.metric("Needs review", len(review))
search = st.text_input("Filter by title or owner").casefold().strip()
visible = [row for row in rows if search in (row["title"] + " " + (row["owner"] or "")).casefold()]
if visible:
    st.dataframe([{key: row[key] for key in task_columns} for row in visible],
                 hide_index=True, use_container_width=True)
if review:
    st.subheader("Review queue")
    for row in review:
        st.write(row["title"])
        st.caption("; ".join(row["review_reasons"]))
for warning in result.warnings:
    st.warning(warning)
st.download_button("Download JSON preview", json.dumps(rows, indent=2),
                   file_name="meeting-preview.json", mime="application/json")

st.download_button("Download CSV preview", export_csv(rows), file_name="meeting-preview.csv", mime="text/csv")
