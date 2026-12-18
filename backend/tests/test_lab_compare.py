import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.llm_cockpit import get_case, get_comparison
from compare import compare_file


class LabComparisonTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "responses.json"
        self.rows = get_case("NVDA")["overlays"]

    def replay(self, rows):
        self.path.write_text(json.dumps(rows), encoding="utf-8")
        return compare_file(self.path)

    def test_local_replay(self):
        result = self.replay(self.rows)
        self.assertEqual(result["disagreement_matrix"], get_comparison("NVDA")["disagreement_matrix"])
        self.assertIsNone(result["winner"])

    def test_reject_incompatible_rows(self):
        first, second = self.rows[:2]
        for change in [
            {"provider": first["provider"]}, {"ticker": "OTHER"},
            {"evidence_hash": "other"}, {"data_state": "NOT_GENERATED"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.replay([first, {**second, **change}])
