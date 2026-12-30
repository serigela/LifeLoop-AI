"""SQLite workflow storage with idempotent imports and an approval audit trail."""
from datetime import date, datetime, timezone
import json
import sqlite3



class WorkflowStore:
    def __init__(self, path):
        self.connection = sqlite3.connect(path, timeout=10)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS items (
                item_id TEXT PRIMARY KEY, meeting_id TEXT NOT NULL,
                kind TEXT NOT NULL, title TEXT NOT NULL, evidence TEXT NOT NULL,
                owner TEXT, due TEXT, status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit (
                id INTEGER PRIMARY KEY, item_id TEXT NOT NULL REFERENCES items(item_id),
                action TEXT NOT NULL, actor TEXT NOT NULL, timestamp TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_sequence (
                singleton INTEGER PRIMARY KEY CHECK (singleton=1), last_id INTEGER NOT NULL
            );
            INSERT OR IGNORE INTO audit_sequence SELECT 1, COALESCE(MAX(id),0) FROM audit;
            CREATE INDEX IF NOT EXISTS items_status_due ON items(status, due);
            CREATE INDEX IF NOT EXISTS audit_item_id ON audit(item_id, id);
        """)
        # Migrate existing databases without dropping data or changing item IDs.
        columns = {row["name"] for row in self.connection.execute("PRAGMA table_info(items)")}
        if "source_kind" not in columns:
            try:
                self.connection.execute("ALTER TABLE items ADD COLUMN source_kind TEXT NOT NULL DEFAULT 'legacy'")
                self.connection.commit()
            except sqlite3.OperationalError:
                if "source_kind" not in {row["name"] for row in self.connection.execute("PRAGMA table_info(items)")}:
                    raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.connection.close()

    def _audit(self, item_id, action, actor):
        self.connection.execute("UPDATE audit_sequence SET last_id=last_id+1 WHERE singleton=1")
        revision = self.connection.execute("SELECT last_id FROM audit_sequence WHERE singleton=1").fetchone()[0]
        self.connection.execute("INSERT INTO audit(id, item_id, action, actor, timestamp) VALUES (?, ?, ?, ?, ?)",
                                (revision, item_id, action, actor, datetime.now(timezone.utc).isoformat()))

    def _insert_items(self, items, conflicts=None):
        created = 0
        for item in items:
            status = "review" if item.review_reasons else "open"
            cursor = self.connection.execute(
                "INSERT OR IGNORE INTO items (item_id, meeting_id, kind, title, evidence, owner, due, status, source_kind) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (item.item_id, item.meeting_id, item.kind, item.title, item.evidence,
                 item.owner, item.due.isoformat() if item.due else None, status,
                 "proposal" if item.requires_review else "tagged"))
            if cursor.rowcount:
                created += 1
                self._audit(item.item_id, "imported", "system")
            elif conflicts is not None:
                row = self.connection.execute("SELECT evidence, source_kind FROM items WHERE item_id=?", (item.item_id,)).fetchone()
                if row["evidence"] != item.evidence or row["source_kind"] != ("proposal" if item.requires_review else "tagged"):
                    conflicts.append(item.item_id)
        return created

    def import_with_conflicts(self, items):
        conflicts = []
        with self.connection:
            count = self._insert_items(items, conflicts)
        return count, conflicts

    def import_items(self, items):
        with self.connection:
            return self._insert_items(items)

    def replace_demo_items(self, items):
        """Replace a disposable demo dataset atomically. Never call for persistent user data."""
        with self.connection:
            self.connection.execute("DELETE FROM audit")
            self.connection.execute("DELETE FROM items")
            return self._insert_items(items)

    def list_items(self):
        rows = self.connection.execute("SELECT items.*, COALESCE((SELECT MAX(id) FROM audit WHERE audit.item_id=items.item_id),0) AS revision FROM items ORDER BY meeting_id, item_id")
        return [dict(row) for row in rows]

    def _check_revision(self, item_id, expected_revision):
        if expected_revision is None:
            return
        if type(expected_revision) is not int or expected_revision < 0:
            raise ValueError("invalid item revision")
        actual = self.connection.execute("SELECT COALESCE(MAX(id),0) FROM audit WHERE item_id=?", (item_id,)).fetchone()[0]
        if actual != expected_revision:
            raise ValueError("item changed since inspection; refresh and inspect again")

    def amend(self, item_id, actor, *, owner=None, due=None, expected_revision=None):
        """Correct missing metadata without replacing provenance or source identity."""
        if not isinstance(actor, str) or not actor.strip() or len(actor.strip()) > 200:
            raise ValueError("actor must be 1–200 characters")
        if owner is not None and (not isinstance(owner, str) or not owner.strip() or len(owner) > 200):
            raise ValueError("owner must be 1–200 characters")
        if due is not None and type(due) is not date:
            raise ValueError("due must be a date")
        if owner is None and due is None:
            raise ValueError("provide owner or due")
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self._check_revision(item_id, expected_revision)
            row = self.connection.execute("SELECT * FROM items WHERE item_id=?", (item_id,)).fetchone()
            if row is None or row["status"] not in {"review", "open"}:
                raise ValueError("item not found or closed")
            new_owner = owner.strip() if owner is not None else row["owner"]
            new_due = due.isoformat() if due is not None else row["due"]
            if new_owner == row["owner"] and new_due == row["due"]:
                return False
            cursor = self.connection.execute(
                "UPDATE items SET owner=?, due=? WHERE item_id=? AND status=? AND owner IS ? AND due IS ?",
                (new_owner, new_due, item_id, row["status"], row["owner"], row["due"]))
            if cursor.rowcount != 1:
                raise ValueError("item changed during amendment; retry")
            payload = json.dumps({"owner": [row["owner"], new_owner], "due": [row["due"], new_due]},
                                 ensure_ascii=False, sort_keys=True)
            self._audit(item_id, "amend:" + payload, actor.strip())
            return True

    def transition(self, item_id, action, actor, *, expected_revision=None):
        if not isinstance(actor, str) or not actor.strip() or len(actor.strip()) > 200:
            raise ValueError("actor must be 1–200 characters")
        transitions = {"approve": ("review", "open"), "reject": ("review", "rejected"),
                       "complete": ("open", "completed")}
        if action not in transitions:
            raise ValueError("unsupported action")
        before, after = transitions[action]
        with self.connection:
            self.connection.execute("BEGIN IMMEDIATE")
            self._check_revision(item_id, expected_revision)
            extra = " AND owner IS NOT NULL AND trim(owner) <> '' AND due IS NOT NULL" if action == "approve" else ""
            cursor = self.connection.execute(
                "UPDATE items SET status=? WHERE item_id=? AND status=?" + extra,
                (after, item_id, before))
            if cursor.rowcount != 1:
                raise ValueError("item not found, invalid status transition, or missing metadata; correct owner and deadline before approval")
            self._audit(item_id, action, actor.strip())

    def audit_log(self, item_id):
        return [dict(row) for row in self.connection.execute(
            "SELECT * FROM audit WHERE item_id=? ORDER BY id", (item_id,))]
