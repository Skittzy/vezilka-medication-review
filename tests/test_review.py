import json
import unittest
from unittest.mock import patch

from backend.extraction import Extraction, ExtractionError
from backend.main import app


class ReviewTest(unittest.IsolatedAsyncioTestCase):
    async def request(self, method, path, payload=None):
        body = json.dumps(payload).encode()
        messages = []

        async def receive():
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(message):
            messages.append(message)

        await app(
            {
                "type": "http", "method": method, "path": path, "root_path": "",
                "headers": [(b"content-type", b"application/json")],
                "query_string": b"", "http_version": "1.1", "scheme": "http",
            },
            receive,
            send,
        )
        data = b"".join(m.get("body", b"") for m in messages)
        return messages[0]["status"], json.loads(data)

    async def test_loads_selected_history_and_reports_integration_pending(self):
        def extraction(current, prior):
            self.assertEqual(current["text"], "Разгледувам спиронолактон.")
            self.assertEqual(current["entry_date"], "2026-12-08")
            self.assertTrue(all(e["document_id"].startswith("SYN-002-") for e in prior))
            self.assertEqual(len(prior), 2)
            return Extraction(
                proposed_medicine={
                    "name": "спиронолактон", "document_id": current["document_id"],
                    "quote": current["text"],
                },
                medicines=[{
                    "name": "eplerenon", "document_id": prior[-1]["document_id"],
                    "quote": "Eplerenonot e prekinat na priem, ne e vraten pri otpust.",
                    "status": "stopped",
                }],
                diagnoses=[],
            )

        with patch("backend.main.extract", side_effect=extraction):
            status, result = await self.request("POST", "/review", {
                "case_id": "SYN-002", "encounter_text": "Разгледувам спиронолактон.",
            })
        self.assertEqual(status, 200)
        self.assertEqual(result["extraction"]["medicines"][0]["status"], "stopped")
        self.assertEqual(result["interaction_check"], "pending_integration")
        self.assertEqual(result["outcome"], "extraction_complete")

    async def test_failure_unknown_case_and_blank_input(self):
        with patch("backend.main.extract", side_effect=ExtractionError("Model unavailable.")) as extractor:
            status, result = await self.request("POST", "/review", {
                "case_id": "SYN-001", "encounter_text": "Предлог за терапија.",
            })
            self.assertEqual(status, 503)
            self.assertEqual(result["detail"]["outcome"], "check_failed")
            status, _ = await self.request("POST", "/review", {
                "case_id": "absent", "encounter_text": "Предлог за терапија.",
            })
            self.assertEqual(status, 404)
            status, _ = await self.request("POST", "/review", {
                "case_id": "SYN-001", "encounter_text": " ",
            })
            self.assertEqual(status, 422)
            extractor.assert_called_once()
        status, _ = await self.request("GET", "/health")
        self.assertEqual(status, 200)
