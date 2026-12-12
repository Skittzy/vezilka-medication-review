import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from backend.extraction import ExtractionError
from backend.main import app
from data.interactions.import_data import build


class ReviewTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        db = Path(directory.name) / "interactions.sqlite"
        build(db)
        patcher = patch("backend.interactions.DATABASE", db)
        patcher.start()
        cls.addClassCleanup(patcher.stop)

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

    async def test_same_proposal_against_three_real_histories(self):
        text = "Предлагам кларитромицин."
        cases = [
            ("SYN-001", "еплереон", "taking", "conflict"),
            ("SYN-002", "Eplerenonot", "stopped", "stopped"),
            ("SYN-003", "Eplerenone Sandoz", "unknown", "needs_confirmation"),
        ]
        for case, name, use, outcome in cases:
            with self.subTest(case=case), patch.dict("os.environ", {"VEZILKA_API_KEY": "test"}), patch(
                "backend.extraction.requests.post"
            ) as post:
                def model_reply(*args, **kwargs):
                    entries = json.loads(kwargs["json"]["messages"][1]["content"])
                    current = entries["current_entry"]
                    prior = entries["prior_entries"]
                    self.assertTrue(all(doc["document_id"].startswith(case) for doc in prior))
                    note = prior[-1]
                    self.assertIn(name.casefold(), note["text"].casefold())
                    output = {
                        "proposed_medicine": {"name": "кларитромицин", "quote": text,
                                              "document_id": current["document_id"]},
                        "medicines": [{"name": name, "status": use, "quote": note["text"],
                                      "document_id": note["document_id"]}], "diagnoses": [],
                    }
                    response = Mock()
                    response.json.return_value = {"choices": [{"finish_reason": "stop",
                        "message": {"content": json.dumps(output)}}]}
                    return response
                post.side_effect = model_reply
                status, result = await self.request("POST", "/review",
                    {"case_id": case, "encounter_text": text})
                self.assertEqual(status, 200)
                self.assertEqual(result["outcome"], outcome)
                finding = result["findings"][0]
                self.assertEqual(finding["evidence"][0]["document_id"], case + "-2")
                self.assertEqual(finding["interaction"]["severity"], "Major")
                self.assertTrue(finding["interaction"]["source_url"].endswith("/67776/"))
                post.assert_called_once()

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
