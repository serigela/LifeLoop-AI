"""Load an existing SQLite snapshot without creating or modifying a database."""
from pathlib import Path
import sqlite3
from contextlib import closing


def read_items(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(
            "SELECT * FROM items ORDER BY meeting_id, item_id")]
