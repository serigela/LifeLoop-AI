import json
import subprocess
import sys
import unittest
from pathlib import Path

from workflow.llm_extract import ai_preview, model_candidates


class AIExtractionTests(unittest.TestCase):
    def test_model_output_validated_and_never_auto_approved(self):
        notes = "Alex will request quotes by 2027-01-23."
        candidate = {"kind": "task", "title": "request quotes", "owner": "Alex",
                     "due": "2027-01-23", "evidence": notes}
        def fake(system, data):
            self.assertIn("untrusted data", system)
            self.assertEqual(json.loads(data)["meeting_notes"], notes)
            return json.dumps([candidate, {**candidate, "owner": "Invented"}])
        preview = ai_preview("m", notes, model="test", invoke=fake)
        self.assertEqual(len(preview["items"]), 1)
        self.assertEqual(len(preview["warnings"]), 1)
        self.assertIn("external proposal requires verification", preview["items"][0]["review_reasons"])

    def test_invalid_model_response_fails_closed(self):
        with self.assertRaises(ValueError):
            model_candidates("notes", model="test", invoke=lambda *_: "not JSON")

    def test_cli_refuses_implicit_external_access(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, str(root / "ai_preview.py"), "m",
                                 str(root / "data/meeting_notes_example.txt"), "--model", "test"],
                                capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("explicit --allow-external", result.stderr)
