"""Prepared extraction snapshots for the synthetic demo."""

import hashlib
import json
from pathlib import Path

from .extraction import PROMPT, Entry, Extraction, model_name, validate_evidence

PRESETS = Path(__file__).resolve().parents[1] / "demo-design" / "demo-presets.json"
PREPARED_DRAFT_ID = "demo-draft"


def load_presets():
    return json.loads(PRESETS.read_text(encoding="utf-8"))


def fingerprint(case_id, current, prior, model):
    payload = {
        "case_id": case_id,
        "model": model,
        "prompt": PROMPT,
        "current_entry": current.model_dump(mode="json", exclude={"document_id"}),
        "prior_entries": [entry.model_dump(mode="json") for entry in prior],
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def prepared_extraction(case_id: str, current: Entry, prior: list[Entry]) -> Extraction | None:
    presets = load_presets()
    model = model_name()
    if presets["model"] != model:
        return None
    for preset in presets["scenarios"]:
        if preset["case_id"] != case_id or preset["encounter_text"] != current.text:
            continue
        if preset["fingerprint"] != fingerprint(case_id, current, prior, model):
            return None
        result = Extraction.model_validate(preset["extraction"])
        for finding in result.evidence():
            if finding.document_id == PREPARED_DRAFT_ID:
                finding.document_id = current.document_id
        validate_evidence(result, current, prior)
        return result
    return None
