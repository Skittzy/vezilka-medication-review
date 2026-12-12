import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.ontology import resolve
from backend.review import check_interactions
from data.interactions.import_data import build


class ReviewLogicTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        db = Path(directory.name) / "interactions.sqlite"
        build(db)
        patcher = patch("backend.interactions.DATABASE", db)
        patcher.start()
        cls.addClassCleanup(patcher.stop)

    def check(self, *mentions):
        medicines = [{"name": name, "status": status, "document_id": doc, "quote": quote}
                     for name, status, doc, quote in mentions]
        return check_interactions({"proposed_medicine": {"name": "кларитромицин"},
                                   "medicines": medicines}, {"old": "2026-12-01", "now": "2026-12-08"})

    def test_status_of_verified_pair_and_aliases(self):
        for status, expected in [("taking", "conflict"), ("stopped", "stopped"),
                                 ("unknown", "needs_confirmation")]:
            with self.subTest(status=status):
                result = self.check(("еплереон", status, "now", "chart quote"))
                self.assertEqual(result["outcome"], expected)
                self.assertEqual(result["findings"][0]["interaction"]["severity"], "Major")

    def test_newer_stop_and_conflicting_concurrent_evidence(self):
        result = self.check(("Eplerenone Sandoz", "taking", "old", "taking"),
                            ("eplerenon", "stopped", "now", "stopped"))
        self.assertEqual(result["outcome"], "stopped")
        result = self.check(("Eplerenone Sandoz", "taking", "now", "taking"),
                            ("еплеренон", "stopped", "now", "stopped"))
        self.assertEqual(result["outcome"], "needs_confirmation")
        self.assertEqual(len(result["findings"][0]["evidence"]), 2)

    def test_below_threshold_and_multiple_medications(self):
        minor = ("fluconazole", "taking", "now", "ongoing")
        self.assertEqual(self.check(minor)["outcome"], "no_major_alert")
        result = self.check(minor, ("eplerenone", "taking", "old", "ongoing"))
        self.assertEqual(result["outcome"], "conflict")
        self.assertEqual(len(result["findings"]), 2)

    def test_normalizer_handoff_and_uncertainty(self):
        with patch("backend.ontology.normalize") as normalizer:
            normalizer.return_value = {"status": "exact", "ingredients": ["eplerenone"]}
            self.assertEqual(resolve("Inspra")["rxcui"], "298869")
            normalizer.assert_called_once_with("inspra")
            normalizer.return_value = {"status": "exact", "ingredients": ["spironolactone"]}
            self.assertEqual(resolve("spironolactone")["status"], "unsupported")
            normalizer.return_value = {"status": "fuzzy_check", "ingredients": ["eplerenone"]}
            self.assertEqual(resolve("Eplernone")["status"], "ambiguous")
            self.assertEqual(self.check(("eplernone", "taking", "now", "text"))["outcome"], "ambiguous")
