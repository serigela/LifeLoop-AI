# LifeLoop AI

**Meeting workflow automation + personal analytics.** A local proof of concept
that turns meeting notes into trackable work items, flags decisions for human
review, and preserves the original evidence and audit history.

## Run the interview demo (no dependencies or API key)

```bash
python3 scripts/preflight.py
python3 demo_server.py
```

Open the URL printed in your terminal (normally **http://127.0.0.1:8765**). If port 8765 is busy, the launcher selects a free port. The default session uses temporary synthetic data
and is discarded on exit. Reset demo (with confirmation) restores synthetic records and is unavailable with a persistent database. Preview a meeting, import selected tasks, correct
missing metadata, approve decisions for tracking, inspect the audit history,
and export follow-ups. All operations stay on the local machine.

See [the interview walkthrough](docs/DEMO_GUIDE.md) for a 5–7 minute presentation,
architecture, testing commands, and production considerations.

### Optional AI-assisted extraction

The default browser experience uses explicit tagged notes or user-supplied JSON
proposals. To request proposals from an OpenAI model, install the optional
dependencies, configure `OPENAI_API_KEY`, and explicitly authorize transmission:

```bash
pip install -r requirements-llm.txt
python ai_preview.py demo notes.txt --model YOUR_MODEL --allow-external --candidates-only > candidates.json
python workflow_cli.py proposals demo notes.txt candidates.json
```

The model receives the notes only with explicit opt-in. Locally validated
proposals always require human verification; missing, fabricated or malformed
evidence is rejected. Model output creates no tasks automatically. The live
integration requires your own credentials and is not needed for the demo.
Do not submit confidential notes without permission.

## Original personal analytics demo
A local, multi-agent personal analytics demo. Activity, finance, and email agents publish events to an async message bus. An insight agent combines those events into one summary. The dashboard displays the same analysis alongside the underlying sample records.

## What works today

- Activity clustering with scikit-learn over `data/calendar_events.csv`.
- Thirty-day spending totals, category breakdown, and simple amount anomaly detection over `data/transactions.csv`.
- Rule-based summaries of five example emails, with optional OpenAI summarization when configured.
- One-shot JSON demo, continuous async orchestrator, and Streamlit dashboard.
- Unit tests covering sample loading and all three domains in the combined insight.

The calendar and transaction CSVs are synthetic. Their dates are shifted together so the newest row is today; the original spacing and values stay intact. Email records are examples in code. The project does not connect to a live inbox, calendar, or bank account. Spending categories come from the CSV; the demo classifier is trained on those labels but is not used to generate the spending report. Anomaly flags are descriptive and are not financial advice.

## Quick start

Use Python 3.11 or 3.12:

```bash
git clone https://github.com/serigela/LifeLoop-AI.git
cd LifeLoop-AI
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py --once
python -m unittest discover -s tests -v
streamlit run dashboard/lifeloop_app.py
```

`python run.py` starts the long-running agents and writes `lifeloop.log`; stop it with Ctrl+C. The dashboard can run independently. `--once` prints complete JSON without leaving a background process.

For optional LLM summaries, install `requirements-llm.txt` and set `OPENAI_API_KEY`. The default demo needs no key or external service.

## Architecture

`core/message_bus.py` publishes typed events to subscriber queues. `core/orchestrator.py` starts the four agents or executes one complete cycle. `core/sample_data.py` loads and re-dates the bundled CSVs. `agents/insight_agent.py` consumes events and creates the combined summary. `dashboard/lifeloop_app.py` renders that result with sample data for inspection.

## Next steps

Add real data connectors with explicit user authorization, durable event storage, a supervised category classifier evaluated on held-out merchant records, and user-specific anomaly baselines. These are planned features, not current capabilities.

MIT licensed.

## Meeting workflow demo (local)

The separate meeting workflow demonstrates a practical human-in-the-loop automation:
explicitly tagged meeting notes become tasks or decisions, duplicate imports are
ignored, and missing owners/deadlines and decisions are routed to review. It uses
a deterministic parser, **not an LLM**; unstructured lines are reported for manual
review instead of guessing. No information is sent to an external service.

```bash
python workflow_cli.py preview demo data/meeting_notes_example.txt
python workflow_cli.py import demo data/meeting_notes_example.txt
python workflow_cli.py report --as-of 2027-01-16
# Copy an item_id from the report:
python workflow_cli.py review ITEM_ID approve --actor Reviewer
python workflow_cli.py audit ITEM_ID
```

Notes format: `TASK: Collect proposal | owner=Alex | due=2027-01-15`.
Use `DECISION:` for approval requests. Owner and due date may be omitted;
those items are flagged. Dates use YYYY-MM-DD. Approving a review requires a present owner and deadline, and opens
the record for tracking without performing any external business action.
Use `reject` to dismiss a review and `complete` to close an open item.

The default local SQLite database is `workflow.sqlite3` (ignored by Git).
Use `--db PATH` before the command to select another database. The preview
command never creates a database. Reimporting the same meeting ID and exact
item fields preserves status; changed fields create a new item
rather than silently overwriting existing records. Actor names are an audit
label, not an authenticated identity. This is a single-user local prototype;
do not store confidential meeting notes without appropriate access controls.

Open the Meeting Workflow page in the Streamlit dashboard to preview
extraction, review flags and downloadable JSON. It does not write tasks to
the database. The CLI provides persistence, status transitions, follow-up
reports, and audit history.

The async message bus now tracks delivered and dropped events and allows
slow subscribers to time out independently. Optional email LLM calls use
an async timeout and fall back to local summaries; set OPENAI_MODEL to
override the default model.

### Extended local workflow tools

```bash
python workflow_cli.py batch data                     # preview *.txt files
python workflow_cli.py batch data --commit            # explicit import
python workflow_cli.py list --status review
python workflow_cli.py list --owner Alex --search supplier
python workflow_cli.py amend ITEM_ID --actor Reviewer --owner Alex --due 2027-01-25
python workflow_cli.py review ITEM_ID approve --actor Reviewer
python workflow_cli.py metrics
python workflow_cli.py digest --as-of 2027-01-20
python workflow_cli.py export --status open > tasks.csv
```

Batch filenames become meeting IDs; symbolic links are skipped. The parser
accepts numbered and bulleted action items, while ambiguous prose is flagged.
Metadata amendments retain the original item ID and source excerpt, record
old/new values in the audit trail, and do not bypass review. CSV output
neutralizes leading spreadsheet formula characters. Reminder digests are
local previews, never sent automatically.

The optional proposals command accepts JSON candidates from an external
extractor (no model request is made by LifeLoop). Each candidate must have
a literal evidence excerpt from the notes and a title, owner and ISO date
that appear verbatim in that excerpt. Missing owner/date may be null.
All accepted proposals require human verification, since literal evidence
does not prove that the interpretation is correct.

```json
[{"kind":"task","title":"collect quotes","owner":"Alex","due":"2027-01-23",
  "evidence":"Alex will collect quotes by 2027-01-23."}]
```

```bash
python workflow_cli.py proposals MEETING_ID notes.txt candidates.json
python workflow_cli.py proposals MEETING_ID notes.txt candidates.json --commit
```

The Workflow Review dashboard reads the default database from the project root
without modifying it and presents searchable records, counts, and downloadable
reports. Local databases and exported reports can contain sensitive information;
keep them private. These features do not authenticate actors or connect to any
external task system. The original personal analytics demo remains separate.
