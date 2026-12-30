"""Validate external structured extraction proposals against local source notes."""
from datetime import date
from workflow.models import WorkItem


def validate_candidates(meeting_id, notes, candidates):
    """Accept only literal source excerpts; every accepted proposal needs human review."""
    if not isinstance(notes, str) or len(notes) > 100_000:
        raise ValueError("notes must be text of at most 100,000 characters")
    if not isinstance(candidates, list) or len(candidates) > 500:
        raise ValueError("expected a list of at most 500 candidate objects")
    items, warnings, seen = [], [], set()
    for index, candidate in enumerate(candidates, 1):
        try:
            if not isinstance(candidate, dict):
                raise ValueError("candidate must be an object")
            kind, title, evidence = (candidate.get(k) for k in ("kind", "title", "evidence"))
            owner, due_text = candidate.get("owner"), candidate.get("due")
            if not isinstance(evidence, str) or not evidence.strip() or evidence not in notes:
                raise ValueError("evidence must be a literal excerpt of the notes")
            if not isinstance(title, str) or not title.strip() or title not in evidence:
                raise ValueError("title must appear verbatim in evidence")
            if owner is not None and (not isinstance(owner, str) or not owner.strip() or owner not in evidence):
                raise ValueError("owner must appear verbatim in evidence")
            due = None
            if due_text is not None:
                if not isinstance(due_text, str) or due_text not in evidence:
                    raise ValueError("deadline must appear verbatim in evidence")
                due = date.fromisoformat(due_text)
                if due.isoformat() != due_text:
                    raise ValueError("deadline must use YYYY-MM-DD")
            item = WorkItem(meeting_id, kind, title, evidence, owner, due, requires_review=True)
        except (TypeError, ValueError) as exc:
            warnings.append(f"Candidate {index}: {exc}")
            continue
        if item.item_id not in seen:
            items.append(item)
            seen.add(item.item_id)
        else:
            warnings.append(f"Candidate {index}: duplicate work item skipped")
    return items, warnings
