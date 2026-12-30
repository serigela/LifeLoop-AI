"""Portable CSV exports that neutralize spreadsheet formula injection."""
import csv
import io

FIELDS = ("item_id", "meeting_id", "kind", "title", "owner", "due", "status", "source_kind", "evidence")


def safe_cell(value):
    if value is None:
        return ""
    value = str(value)
    # Spreadsheet parsers can discard leading BOMs, whitespace, or control characters.
    index = 0
    while index < len(value) and (value[index].isspace() or value[index] in "\ufeff\u200b"):
        index += 1
    stripped = value[index:]
    if stripped.startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")):
        return "'" + value
    return value


def export_csv(items):
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=FIELDS)
    writer.writeheader()
    for item in items:
        writer.writerow({key: safe_cell(item.get(key)) for key in FIELDS})
    return buffer.getvalue()
