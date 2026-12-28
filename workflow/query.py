"""Pure filtering over workflow records."""
STATUSES = frozenset({"review", "open", "completed", "rejected"})
KINDS = frozenset({"task", "decision"})


def filter_items(items, *, search="", status=None, owner=None, kind=None, meeting=None):
    if status is not None and status not in STATUSES:
        raise ValueError("unknown status")
    if kind is not None and kind not in KINDS:
        raise ValueError("unknown kind")
    terms = search.casefold().split()
    def matches(item):
        haystack = " ".join(str(item.get(field) or "") for field in
                            ("title", "evidence", "owner", "meeting_id")).casefold()
        return (all(term in haystack for term in terms)
                and (status is None or item["status"] == status)
                and (owner is None or (item.get("owner") or "").casefold() == owner.casefold())
                and (kind is None or item["kind"] == kind)
                and (meeting is None or item["meeting_id"] == meeting))
    return sorted((item for item in items if matches(item)), key=lambda x: (x["meeting_id"], x["item_id"]))
