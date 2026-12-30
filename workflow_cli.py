#!/usr/bin/env python3
"""Local meeting workflow. Preview before importing; never contacts external services."""
import argparse
from datetime import date
import json
from pathlib import Path
import sqlite3

from workflow.batch import prepare_batch
from workflow.json_input import load_json
from workflow.candidates import validate_candidates
from workflow.digest import reminder_digest
from workflow.export import export_csv
from workflow.metrics import workflow_metrics
from workflow.handoff import build_handoff
from workflow.parser import parse_notes
from workflow.query import filter_items
from workflow.report import build_report
from workflow.read_only import read_items
from workflow.store import WorkflowStore


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="workflow.sqlite3")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("preview", "import"):
        sub = commands.add_parser(command)
        sub.add_argument("meeting_id")
        sub.add_argument("file", type=Path)
    proposals = commands.add_parser("proposals")
    proposals.add_argument("meeting_id")
    proposals.add_argument("notes", type=Path)
    proposals.add_argument("json_file", type=Path)
    proposals.add_argument("--commit", action="store_true")
    batch = commands.add_parser("batch")
    batch.add_argument("directory", type=Path)
    batch.add_argument("--commit", action="store_true")
    for name in ("report", "digest"):
        sub = commands.add_parser(name)
        sub.add_argument("--as-of", type=date.fromisoformat, default=None)
    for name in ("list", "export", "handoff"):
        sub = commands.add_parser(name)
        sub.add_argument("--search", default="")
        sub.add_argument("--status", choices=["review", "open", "completed", "rejected"])
        sub.add_argument("--owner")
        sub.add_argument("--kind", choices=["task", "decision"])
        sub.add_argument("--meeting")
        if name == "handoff":
            sub.add_argument("--ready", action="store_true")
            sub.add_argument("--as-of", type=date.fromisoformat)
    commands.add_parser("metrics")
    review = commands.add_parser("review")
    review.add_argument("item_id")
    review.add_argument("action", choices=["approve", "reject", "complete"])
    review.add_argument("--actor", required=True)
    amend = commands.add_parser("amend")
    amend.add_argument("item_id")
    amend.add_argument("--actor", required=True)
    amend.add_argument("--owner")
    amend.add_argument("--due", type=date.fromisoformat)
    audit = commands.add_parser("audit")
    audit.add_argument("item_id")
    args = parser.parse_args(argv)
    try:
        if args.command in ("preview", "import", "proposals", "batch"):
            if args.command == "batch":
                items, warnings = prepare_batch(args.directory)
            elif args.command == "proposals":
                items, warnings = validate_candidates(args.meeting_id,
                    args.notes.read_text(encoding="utf-8-sig"),
                    load_json(args.json_file.read_text(encoding="utf-8-sig")))
            else:
                parsed = parse_notes(args.meeting_id, args.file.read_text(encoding="utf-8-sig"))
                items, warnings = parsed.items, parsed.warnings
            output = {"items": [item.to_dict() for item in items], "warnings": list(warnings)}
            if args.command == "import" or getattr(args, "commit", False):
                with WorkflowStore(args.db) as store:
                    output["created"] = store.import_items(items)
        elif args.command in {"report", "digest", "metrics", "list", "export", "handoff"}:
            rows=read_items(args.db)
            if args.command=="report": output=build_report(rows,args.as_of)
            elif args.command=="digest": output=reminder_digest(rows,args.as_of)
            elif args.command=="metrics": output=workflow_metrics(rows)
            else:
                output=filter_items(rows,search=args.search,status=args.status,owner=args.owner,kind=args.kind,meeting=args.meeting)
                if args.command=="export":
                    print(export_csv(output),end="");return
                if args.command=="handoff":
                    output=build_handoff(output,args.as_of or date.today(),ready_only=args.ready)
        else:
            with WorkflowStore(args.db) as store:
                if args.command == "review":
                    store.transition(args.item_id, args.action, args.actor)
                    output = {"item_id": args.item_id, "action": args.action}
                elif args.command == "amend":
                    changed = store.amend(args.item_id, args.actor, owner=args.owner, due=args.due)
                    output = {"item_id": args.item_id, "changed": changed}
                else:
                    output = store.audit_log(args.item_id)
        print(json.dumps(output, indent=2))
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
