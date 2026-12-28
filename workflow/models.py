"""Typed, local-only meeting workflow records."""
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json


@dataclass(frozen=True)
class WorkItem:
    meeting_id: str
    kind: str
    title: str
    evidence: str
    owner: str | None = None
    due: date | None = None
    requires_review: bool = False

    def __post_init__(self):
        if not isinstance(self.requires_review, bool):
            raise ValueError("requires_review must be boolean")
        if self.due is not None and type(self.due) is not date:
            raise ValueError("due must be a date")
        for name, value, limit in (("meeting ID", self.meeting_id, 200),
                                   ("title", self.title, 1000),
                                   ("evidence", self.evidence, 10000)):
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise ValueError(f"{name} must be 1–{limit} characters")
        if self.owner is not None and (not isinstance(self.owner, str) or len(self.owner) > 200):
            raise ValueError("owner must be at most 200 characters")
        if not isinstance(self.kind, str) or self.kind not in {"task", "decision"}:
            raise ValueError("kind must be task or decision")
        if not all(value.strip() for value in (self.meeting_id, self.title, self.evidence)):
            raise ValueError("meeting ID, title and evidence are required")
        if self.owner is not None and not self.owner.strip():
            raise ValueError("owner must be nonempty or None")

    @property
    def item_id(self) -> str:
        """Stable identifier for identical imports, independent of line position."""
        identity = [self.meeting_id, self.kind, self.title.casefold(),
                    self.owner.casefold() if self.owner else None,
                    self.due.isoformat() if self.due else None]
        return sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()

    @property
    def review_reasons(self) -> tuple[str, ...]:
        reasons = []
        if self.requires_review:
            reasons.append("external proposal requires verification")
        if self.kind == "decision":
            reasons.append("decision requires approval")
        if not self.owner:
            reasons.append("missing owner")
        if not self.due:
            reasons.append("missing deadline")
        return tuple(reasons)

    def to_dict(self) -> dict:
        return {"item_id": self.item_id, "meeting_id": self.meeting_id,
                "kind": self.kind, "title": self.title, "evidence": self.evidence,
                "owner": self.owner, "due": self.due.isoformat() if self.due else None,
                "review_reasons": list(self.review_reasons)}
