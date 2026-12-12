# VEZILKA medication review

## Goal and scope

Build a working hackathon demo for a specialist checking a proposed medicine against a patient's current medicines. Use dated, synthetic Macedonian chart notes. Let the specialist inspect the evidence and make the prescribing decision.

Build the drug–drug interaction workflow first. Heart and kidney diagnoses provide context. Leave allergy screening, drug–disease rules, dosing, replacement recommendations, OCR, real patient uploads and clinical system integration outside this demo.

## Stack and data

- Use Python, FastAPI, Pydantic and SQLite. Test the backend through FastAPI's `/docs`. Serve one Macedonian-language page with HTML, CSS and vanilla JavaScript from the same app.
- Use **RxNorm via RxNav** to verify active-ingredient RxCUIs. Store reviewed Macedonian brand, generic and Latin/Cyrillic aliases for demo medicines. Keep external IDs as strings and ask for confirmation when a name is ambiguous.
- Use **DDInter 2.0** for interaction records. Import a verified subset into SQLite, with explicit RxCUI-to-DDInter ID mappings, source links, import date, attribution and severity when supplied. Check its data terms before distributing an extract.
- The starting scenario is proposed spironolactone and charted eplerenone. The Macedonian product label supports the scenario. Verify that the exact pair is in the selected DDInter data before presenting it as covered. If absent, agree on another verified DDInter pair and update the fixtures together. Use the local medicines register for product names and supporting label evidence.

## Review contract

1. `POST /review` takes `case_id` and `encounter_text`, the clinician's complete current free-text entry. The server supplies the encounter date and loads earlier raw entries for that patient. Each encounter has one text field. IDs, dates and titles are metadata. The input has no separate symptom, diagnosis or medication fields.
2. Use one bounded server-side Qwen call through the event's LiteLLM endpoint per uncached review. Pass `current_entry` and `prior_entries` separately. Each entry contains `document_id`, `entry_date` and exact `text`. Use a server-assigned ID for the current draft. Extract the new proposal separately from existing medication and diagnosis mentions, even when both occur in the current text. Validate the schema, source ID and verbatim quote against the supplied entries. Classify drugs as `taking`, `stopped` or `unknown` and diagnoses as `active`, `resolved` or `unknown`. An entry date timestamps the evidence. Leave medication start and stop dates unknown when the text omits them. A historical prescription alone gives `unknown`. A recent explicit report of ongoing use or discontinuation can establish the corresponding chart status. Preserve uncertainty when evidence conflicts or current use is unclear.
3. Normalize both sides through the RxNav-backed mappings. Use Python and SQLite to compare the proposed ingredient against the patient's mapped ingredients. A documented pair with current use triggers a warning. A documented pair with stopped use does not trigger the concurrent-use warning. Unknown use of a documented pair requires clinician confirmation.
4. Distinguish a completed lookup with no recorded pair, an ambiguous name, an unsupported medicine and a failed check. Treat timeout and invalid model output as failed checks. A missing record gives no assurance of safety.
5. Show the dated quote in context, the DDInter source and the local product label when available. Keep clinician confirmation separate from chart evidence and scoped to the encounter. Clear stale results when the inputs change.

Keep credentials server-side and out of Git and logs. Send only synthetic notes to the designated model endpoint. Keep chart text out of terminology requests. Treat notes and model output as untrusted data. The model extracts evidence. Database records and application code determine the finding.

## Ownership and shared interfaces

| Owner | Work | Interface |
|---|---|---|
| Filip · Ontology | `backend/ontology.py`, reviewed aliases and RxNav verification | `resolve(name)` returns an ingredient RxCUI or an unresolved result. |
| Miron · Interactions | `backend/interactions.py`, DDInter import and source attribution | `lookup(rxcui_a, rxcui_b)` returns a sourced record, no recorded pair or outside coverage. Test both pair orders. |
| Matej · Extraction and integration | `backend/extraction.py`, `backend/main.py`, guest demo page | `extract(current_entry, prior_entries)` returns the proposed name and chart mentions. Wire the route using test doubles until A and B merge. |

Read `README.md` for setup. Use `demo-design/demo.sql` and `demo-design/review-examples.json` as starting fixtures. The existing examples illustrate the outcomes using a local label. Add verified DDInter evidence to the integrated path. Keep expected answers and case-specific branching out of runtime review.

Work in separate clones on main. Follow TEAM_TASKS.md for strict file ownership, shared-file coordination, contracts and push commands. Integrate one complete paragraph-to-evidence path before polishing the UI. Check deployment access to the model early.

## Verify before handing off

- Run the same current encounter text against three histories with taking, stopped and unknown evidence. Include a current draft that mentions both a new proposal and existing therapy. Test an old prescription alone, a negation, contradictory notes and mixed-script or ambiguous names.
- Check an unsupported medicine, a covered lookup with no recorded pair and a simulated model failure. Verify that all produce distinct results.
- Open the original note and interaction record. Check that a quote belongs to the selected case and that changing case clears any confirmation.
- Run a real review as a signed-out visitor on the deployed app. Report what ran, any data coverage gaps and whether the model was called live.
