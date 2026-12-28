#!/usr/bin/env python3
"""Local meeting workflow. Preview before importing; never contacts external services."""
import argparse
from datetime import date
import json
from pathlib import Path

from workflow.parser import parse_notes
from workflow.report import build_report
from workflow.store import WorkflowStore


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="workflow.sqlite3")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("preview", "import"):
        sub = commands.add_parser(command)
        sub.add_argument("meeting_id")
        sub.add_argument("file", type=Path)
    report = commands.add_parser("report")
    report.add_argument("--as-of", type=date.fromisoformat, default=None)
    review = commands.add_parser("review")
    review.add_argument("item_id")
    review.add_argument("action", choices=["approve", "reject", "complete"])
    review.add_argument("--actor", required=True)
    audit = commands.add_parser("audit")
    audit.add_argument("item_id")
    args = parser.parse_args(argv)
    try:
        if args.command in ("preview", "import"):
            parsed = parse_notes(args.meeting_id, args.file.read_text(encoding="utf-8"))
            output = {"items": [item.to_dict() for item in parsed.items],
                      "warnings": list(parsed.warnings)}
            if args.command == "import":
                with WorkflowStore(args.db) as store:
                    output["created"] = store.import_items(parsed.items)
        else:
            with WorkflowStore(args.db) as store:
                if args.command == "report":
                    output = build_report(store.list_items(), args.as_of)
                elif args.command == "review":
                    store.transition(args.item_id, args.action, args.actor)
                    output = {"item_id": args.item_id, "action": args.action}
                else:
                    output = store.audit_log(args.item_id)
        print(json.dumps(output, indent=2))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
