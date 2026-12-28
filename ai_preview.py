#!/usr/bin/env python3
"""Explicitly opt-in external AI extraction, with local validation and no database writes."""
import argparse
import json
from pathlib import Path
import sys

from workflow.llm_extract import ai_preview


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("meeting_id")
    parser.add_argument("notes", type=Path)
    parser.add_argument("--model", required=True, help="A model supported by your configured OpenAI account")
    parser.add_argument("--allow-external", action="store_true", help="Authorize sending these notes to the configured model")
    parser.add_argument("--candidates-only", action="store_true", help="Emit a JSON candidate array for the local proposals preview")
    args = parser.parse_args()
    if not args.allow_external:
        parser.error("explicit --allow-external is required; never submit confidential notes without permission")
    try:
        result = ai_preview(args.meeting_id, args.notes.read_text(encoding="utf-8-sig"), model=args.model)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    except Exception:
        parser.error("external model request failed; no items were written")
    if args.candidates_only:
        for warning in result["warnings"]:
            print(warning, file=sys.stderr)
        print(json.dumps(result["items"], ensure_ascii=False, indent=2))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
