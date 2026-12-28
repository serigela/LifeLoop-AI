import tempfile
import unittest
from pathlib import Path
from workflow.batch import prepare_batch


class BatchTests(unittest.TestCase):
    def test_batch_scopes_identity_by_filename(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for stem in ("a", "b"):
                (root / f"{stem}.txt").write_text("TASK: Follow up", encoding="utf-8")
            (root / "ignored.csv").write_text("ignored")
            (root / "link.txt").symlink_to(root / "a.txt")
            items, warnings = prepare_batch(root)
            self.assertEqual([x.meeting_id for x in items], ["a", "b"])
            self.assertNotEqual(items[0].item_id, items[1].item_id)
            self.assertFalse(warnings)
