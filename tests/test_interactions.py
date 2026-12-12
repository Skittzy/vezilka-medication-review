import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend import interactions
from data.interactions.import_data import build


class InteractionLookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        database = Path(directory.name) / "interactions.sqlite"
        build(database)
        cls.enterClassContext(patch.object(interactions, "DATABASE", database))

    def test_documented_pair_in_both_orders(self):
        result = interactions.lookup("298869", "21212")
        self.assertEqual(result, interactions.lookup("21212", "298869"))
        self.assertEqual(result["status"], "match")
        self.assertEqual(result["severity"], "Major")
        self.assertEqual(result["source_url"], "https://ddinter2.scbdd.com/server/interact/67776/")

    def test_below_threshold_pair_has_no_major_alert(self):
        self.assertEqual(interactions.lookup("21212", "4450"),
                         {"status": "no_recorded_pair", "reason": "no_major_ddinter_alert"})

    def test_spironolactone_is_outside_this_subset(self):
        self.assertEqual(interactions.lookup("9997", "298869")["status"], "outside_coverage")

    def test_unmapped_ingredient(self):
        self.assertEqual(interactions.lookup("0", "298869")["status"], "outside_coverage")
