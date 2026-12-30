"""Conservative extraction from explicitly tagged notes; never invent metadata."""
from dataclasses import dataclass
from datetime import date
import re

from workflow.models import WorkItem

_TAG = re.compile(r"^\s*(?:[-*•]\s*|\d+[.)]\s*)?(TASK|ACTION ITEM|DECISION):\s*(.*)$", re.I)


@dataclass(frozen=True)
class ParseResult:
    items: tuple[WorkItem, ...]
    warnings: tuple[str, ...]


def parse_notes(meeting_id: str, notes: str) -> ParseResult:
    if not isinstance(meeting_id, str) or not meeting_id.strip() or len(meeting_id.strip()) > 200:
        raise ValueError("meeting ID is required")
    if not isinstance(notes, str):
        raise ValueError("notes must be text")
    if len(notes) > 100_000:
        raise ValueError("notes exceed the 100,000 character limit")
    items, warnings, seen = [], [], set()
    for line_number, line in enumerate(notes.lstrip("\ufeff").splitlines(), 1):
        if not line.strip():
            continue
        match = _TAG.match(line)
        if not match:
            warnings.append(f"Line {line_number}: untagged; review manually")
            continue
        kind, content = match.groups()
        title, *fields = [part.strip() for part in content.split("|")]
        metadata = {}
        try:
            for field in fields:
                key, separator, value = field.partition("=")
                key = key.strip().lower()
                if not separator or key not in {"owner", "due"} or key in metadata:
                    raise ValueError("invalid or duplicate metadata field")
                metadata[key] = value.strip()
            due_text = metadata.get("due")
            due = date.fromisoformat(due_text) if due_text else None
            if due_text and due.isoformat() != due_text:
                raise ValueError("deadline must be YYYY-MM-DD")
            item = WorkItem(meeting_id.strip(), ("task" if kind.upper() == "ACTION ITEM" else kind.lower()), title, line.strip(),
                            metadata.get("owner") or None, due)
        except ValueError as exc:
            warnings.append(f"Line {line_number}: {exc}; review manually")
            continue
        if item.item_id not in seen:
            items.append(item)
            seen.add(item.item_id)
        else:
            warnings.append(f"Line {line_number}: duplicate work item skipped")
    return ParseResult(tuple(items), tuple(warnings))
