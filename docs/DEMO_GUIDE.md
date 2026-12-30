# LifeLoop interview walkthrough

**Audience:** small operations team evaluating an automation prototype.
**Duration:** 5–7 minutes. The default demo uses synthetic records and no API keys.

## Launch

From a fresh clone with Python 3.11 or 3.12:

```bash
python3 scripts/preflight.py
python3 demo_server.py
```

Open the URL printed in the terminal (normally http://127.0.0.1:8765). If the default port is occupied, a free port is selected automatically. No package installation is needed for this meeting
workflow. Closing the process deletes its temporary database. To keep an
explicitly selected local database, use `--db workflow.sqlite3`; add `--seed`
only if you intend to insert the synthetic sample records. The Reset demo button is available only for the default disposable database; after confirmation it restores the four synthetic starting records. It is disabled for persistent databases.

## Walkthrough

1. **Business problem (30 seconds).** Meeting notes often contain action items and
   decisions that get lost. The system turns these into trackable work while
   retaining the source and making unclear items visible to a human.
2. **Capture and preview (60 seconds).** The starting screen contains a synthetic
   vendor-planning meeting. Click Extract preview. Four records are extracted;
   the untagged discussion line stays a warning. A missing owner and deadline
   is flagged rather than invented. Uncheck any record you do not want.
3. **Import and deduplication (45 seconds).** Click Import selected. Click again
   to demonstrate that identical imports do not create duplicates.
4. **Review (90 seconds).** Open Review queue, inspect Schedule supplier
   follow-up, add an owner and date, and save. The original note remains
   unchanged. Approval becomes available only after missing metadata is fixed.
   Approve for tracking; this does not approve a real purchase or send a message.
   Mark completed and look at the audit history.
5. **Follow-up (45 seconds).** Open Follow-ups, filter records, and open Reminder
   preview. Export a CSV. The preview groups due and overdue work by owner;
   no email or external task is sent.
6. **AI extension (60 seconds).** Explain that the default parser is deterministic
   and offline. An optional extractor can return structured candidate JSON;
   the app checks literal source evidence and routes every accepted proposal to
   review. This supports integrating a model without trusting its output blindly.
   Switch to External JSON proposals and click Load sample to demonstrate a handwritten candidate fixture without a model call. The CLI requires explicit permission before sending notes to a configured model.
7. **Tradeoffs (30 seconds).** SQLite and a loopback web server minimize setup
   and keep the prototype local. The system is not authenticated, multi-tenant,
   or connected to the company's tools; those would be the next steps after
   understanding its actual requirements.

## Architecture

```text
Notes / optional model proposal
         |
  extraction + evidence validation
         |
  selective import (stable IDs)
         |
  SQLite items + audit history
         |
  review / corrections / completion
         |
  follow-up digest + CSV export
```

The Python HTTP API and CLI both use the workflow modules. Browser UI calls the
local API. The original personal analytics subsystem remains separate, with
asynchronous activity, finance and email agents.

## Testing and reliability

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python run.py --once
# Browser-specific optional check:
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_smoke.py
```

The tests cover metadata validation, duplicate imports, evidence constraints,
status transitions, audit history, export protection, local HTTP origin/token
checks and agent cleanup. The browser check exercises capture, import, correction,
approval, completion, reminders and a narrow viewport.

## Production next steps

- Learn the team's meeting tools and intended task destination, then build one
  authorized integration with idempotent delivery and failure recovery.
- Add authenticated user identities, role permissions, an encrypted data store,
  retention/deletion controls, and secrets management.
- Evaluate extraction quality against a representative, consented labeled dataset;
  measure false positives and missed action items rather than claim accuracy.
- Add rate limits, monitoring, retries and deployment security appropriate to the
  selected infrastructure. Test accessibility with users.
- Validate live model behavior, cost and latency before enabling it on real notes.

Do not present this prototype as already integrated with company systems or as
having validated a live model. Its default workflows are fully offline.

## Presentation-day checklist

- Clone or pull the repository before the call. Do not update it mid-demo.
- Run the dependency-free preflight: `python3 scripts/preflight.py`.
- Start `python3 demo_server.py` and use the exact URL printed in the terminal.
- Rehearse once, then click Reset demo and confirm. Keep the terminal running.
- If the default port is already taken, the launcher chooses another one;
  `python3 demo_server.py --port 0` explicitly chooses a free port.
- If a request fails or the local server stops, restart it and reload the page.
  Default disposable demo records are restored on restart; persistent data is
  not reset. No API key, Wi-Fi, or third-party platform is needed.
- Keep the README and CI screenshot artifact available as a backup if screen
  sharing or the local browser is unavailable.


## Presentation-day checks (2026-12-29)

1. Run `python3 scripts/preflight.py` before joining the meeting. This is a
   dependency-free HTTP rehearsal, not a screenshot or a claim of production availability.
2. Run `python3 demo_server.py`; open the printed loopback URL. If the initial browser
   session fails, use **Reconnect** after checking the terminal. The default session
   is disposable; do not enter confidential employer or client notes.
3. Load the sample, extract, point to the source excerpts, clear selection, choose
   records, and import. Explain that re-importing identical input is idempotent;
   the browser also submits an extraction digest to detect evidence changes.
4. Open a flagged item, fill owner/deadline, save, approve, and show the readable
   before-and-after audit. Filter the queue and download only matching records.
5. Show externally supplied JSON proposals as an optional integration seam;
   local tagged extraction is deterministic and no model call is made by the browser.
6. Reset the disposable dataset between runs. Persistent database reset is blocked.

The browser smoke test covers keyboard-friendly named controls, recovery and
workflow completion. Run `python3 scripts/browser_smoke.py` after installing
Playwright and Chromium. The macOS job is a separate runner check; a cancelled
runner is not evidence of a passing or failing application test.


## Follow-up handoff walkthrough

After completing an item, select a meeting and work type. Download CSV for a
source-aware spreadsheet, or Handoff JSON for a structured integration example.
The JSON excludes raw source evidence but may still contain sensitive task
titles and owner names; it is a local download, never automatically transmitted.
The item detail offers an item-scoped audit CSV. Use two browser tabs to explain
how audit revisions prevent stale metadata edits. Read-only CLI queries require
an existing database; they do not initialize or silently migrate one.

Limits: this is a localhost proof of concept, not a multi-user authorization
system. Reviewer names are labels rather than authenticated identities. Browser
revisions detect competing mutations within a session; resetting the synthetic
demo invalidates the working session history. Keep employer notes out of demos.

### Ready handoff and revision safety

Use **Ready handoff** to download only open records with an owner and deadline.
The general **Handoff JSON** includes review and closed records; both exports
respect queue filters and omit the raw evidence field (titles may still contain
sensitive information). No external service receives the export. Use **Clear
filters** to restore the full queue. The CLI equivalent is
`python workflow_cli.py --db PATH handoff --ready`.
A duplicate with differing evidence preserves the original and returns a
warning. Resetting the disposable dataset advances audit revisions, so a tab
opened before reset cannot silently amend a newly restored item.
