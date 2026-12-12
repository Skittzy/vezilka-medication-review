import json
import os
import sqlite3
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.extraction import ExtractionError, extract


class ExtractionTest(unittest.TestCase):
    def test_later_stop_supersedes_older_use_and_quotes_must_match(self):
        old_quote = "Vika deka pie eplerenon 25 mg na sabajle."
        stop_quote = "Eplerenonot e prekinat na priem, ne e vraten pri otpust."
        proposal_quote = "Razgleduvam da prepisam spironolakton."
        prior = [
            {"document_id": "DOC-1", "entry_date": "2026-11-20", "text": old_quote},
            {"document_id": "DOC-2", "entry_date": "2026-12-04", "text": stop_quote},
        ]
        current = {"document_id": "DOC-3", "entry_date": "2026-12-08", "text": proposal_quote}
        output = {
            "proposed_medicine": {
                "name": "spironolakton",
                "document_id": "DOC-3",
                "quote": proposal_quote,
            },
            "medicines": [
                {"name": "eplerenon", "status": "taking", "document_id": "DOC-1", "quote": old_quote},
                {"name": "Eplerenon", "status": "stopped", "document_id": "DOC-2", "quote": stop_quote},
            ],
            "diagnoses": [],
        }
        with patch.dict("os.environ", {"VEZILKA_API_KEY": "test-key", "VEZILKA_MODEL": "qwen4-11"}):
            with patch("backend.extraction.requests.post") as post:
                post.return_value.json.side_effect = lambda: {
                    "choices": [{
                        "finish_reason": "stop",
                        "message": {"content": "```json\n" + json.dumps(output) + "\n```"},
                    }],
                }
                result = extract(current, prior)
                post.assert_called_once()
                self.assertEqual(post.call_args.kwargs["json"]["model"], "qwen4-11")
                self.assertEqual(len(result.medicines), 1)
                medicine = result.medicines[0]
                self.assertEqual((medicine.status, medicine.document_id, medicine.quote),
                                 ("stopped", "DOC-2", stop_quote))

                output["medicines"][1]["quote"] = old_quote
                with self.assertRaisesRegex(ExtractionError, "cited entry"):
                    extract(current, prior)

                output["medicines"][1]["quote"] = stop_quote
                output["medicines"][1]["status"] = "invalid"
                with self.assertRaisesRegex(ExtractionError, "invalid extraction"):
                    extract(current, prior)


def model_response(output):
    return {
        "choices": [{
            "finish_reason": "stop",
            "message": {"content": json.dumps(output, ensure_ascii=False)},
        }],
    }


class EvidenceStatesTest(unittest.TestCase):
    def test_same_date_conflicting_statuses_stay_unknown(self):
        current = {"document_id": "NOW", "entry_date": "2026-12-08", "text": "Контрола."}
        prior = [
            {"document_id": "A", "entry_date": "2026-12-07", "text": "Зема еплеренон."},
            {"document_id": "B", "entry_date": "2026-12-07", "text": "Не зема еплеренон."},
        ]
        output = {
            "proposed_medicine": None,
            "medicines": [
                {"name": "еплеренон", "status": "taking", "document_id": "A", "quote": prior[0]["text"]},
                {"name": "еплеренон", "status": "stopped", "document_id": "B", "quote": prior[1]["text"]},
            ],
            "diagnoses": [],
        }
        with patch.dict("os.environ", {"VEZILKA_API_KEY": "test-key"}):
            with patch("backend.extraction.requests.post") as post:
                post.return_value.json.return_value = model_response(output)
                result = extract(current, prior)
        self.assertEqual(len(result.medicines), 1)
        self.assertEqual(result.medicines[0].status, "unknown")

    def test_diagnosis_schema_and_quote_validation(self):
        note = "ХББ 3б. Пневмонијата е излекувана."
        current = {"document_id": "NOW", "entry_date": "2026-12-08", "text": note}
        output = {
            "proposed_medicine": None, "medicines": [],
            "diagnoses": [
                {"name": "ХББ 3б", "status": "active", "document_id": "NOW", "quote": "ХББ 3б."},
                {"name": "Пневмонијата", "status": "resolved", "document_id": "NOW", "quote": "Пневмонијата е излекувана."},
            ],
        }
        with patch.dict("os.environ", {"VEZILKA_API_KEY": "test-key"}):
            with patch("backend.extraction.requests.post") as post:
                post.return_value.json.side_effect = lambda: model_response(output)
                result = extract(current, [])
                self.assertEqual([d.status for d in result.diagnoses], ["active", "resolved"])
                output["diagnoses"][0]["quote"] = "ХББ 4."
                with self.assertRaisesRegex(ExtractionError, "cited entry"):
                    extract(current, [])
                output["diagnoses"][0]["quote"] = "ХББ 3б."
                output["diagnoses"][0]["status"] = "taking"
                with self.assertRaisesRegex(ExtractionError, "invalid extraction"):
                    extract(current, [])


# These opt-in checks exercise the actual prompt and model, rather than supplying
# expected extractions as a mocked response. They consume the team's GPU quota.
@unittest.skipUnless(
    os.environ.get("RUN_LIVE_EXTRACTION_TESTS") == "1",
    "Set RUN_LIVE_EXTRACTION_TESTS=1 with VEZILKA credentials for live tests.",
)
class LiveExtractionTest(unittest.TestCase):
    def run_note(self, text):
        return extract(
            {"document_id": "NOW", "entry_date": "2026-12-08", "text": text},
            [],
        )

    def test_active_medicine_and_diagnosis(self):
        result = self.run_note(
            "Редовно зема еплеренон 25 мг. Има хронична срцева слабост."
        )
        self.assertEqual([m.status for m in result.medicines], ["taking"])
        self.assertEqual([d.status for d in result.diagnoses], ["active"])

    def test_stopped_and_all_fixture_diagnoses_including_hbb(self):
        root = Path(__file__).resolve().parent.parent
        db = sqlite3.connect(":memory:")
        try:
            db.executescript((root / "demo-design/demo.sql").read_text())
            rows = db.execute(
                "SELECT id, document_date, text_mk FROM document "
                "WHERE case_id = ? ORDER BY document_date, id", ("SYN-002",),
            ).fetchall()
        finally:
            db.close()
        result = extract(
            {"document_id": "NOW", "entry_date": "2026-12-08",
             "text": "Разгледувам да препишам спиронолактон."},
            [dict(zip(("document_id", "entry_date", "text"), row)) for row in rows],
        )
        self.assertEqual(len(result.medicines), 1)
        self.assertEqual(result.medicines[0].status, "stopped")
        self.assertEqual(result.medicines[0].document_id, "SYN-002-2")
        names = [d.name.casefold() for d in result.diagnoses]
        for expected in ("hbb 3b", "hronicna srceva slabost", "af", "akutno bubrezno ostetuvanje"):
            self.assertTrue(any(expected in name for name in names), (expected, names))

    def test_unknown_current_use(self):
        result = self.run_note("Не е познато дали пациентот сè уште зема еплеренон.")
        self.assertEqual([m.status for m in result.medicines], ["unknown"])

    def test_unresolved_contradiction(self):
        result = self.run_note(
            "Пациентот вели дека зема еплеренон. Ќерката вели дека не го зема. "
            "Не успеавме да утврдиме кој податок е точен."
        )
        self.assertEqual([m.status for m in result.medicines], ["unknown"])

    def test_historical_prescription_alone(self):
        result = extract(
            {"document_id": "NOW", "entry_date": "2026-12-08", "text": "На контрола поради замор."},
            [{"document_id": "OLD", "entry_date": "2026-10-15",
              "text": "Препишувам еплеренон 25 мг наутро."}],
        )
        self.assertEqual([m.status for m in result.medicines], ["unknown"])

    def test_resolved_diagnosis(self):
        result = self.run_note("Пневмонијата е излекувана. Контролниот наод е уреден.")
        self.assertEqual([d.status for d in result.diagnoses], ["resolved"])

    def test_historical_diagnosis_with_unclear_current_status(self):
        result = self.run_note(
            "Во извештај од 2018 пишува анемија. Нема понови податоци дали сè уште ја има."
        )
        self.assertEqual([d.status for d in result.diagnoses], ["unknown"])
