# Vezilka medication review

A hackathon prototype for checking a proposed medicine against current therapy in synthetic Macedonian patient notes. RxNav supplies ingredient mappings and DDInter supplies interaction records. Start the backend locally:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

Open http://127.0.0.1:8000/docs and run GET /health. This starter checks that the server runs. The team tasks below implement prescription review.

## Three people, three independent first tasks

| Owner | Files to own | First deliverable |
|---|---|---|
| A · Medicine names | backend/ontology.py and alias fixtures | Map the proposed medicine and chart mentions from Macedonian brand or generic names to RxNorm ingredient IDs. Keep the RxNav response used to verify each demo mapping. Return an unresolved result for an ambiguous name. |
| B · Interactions | backend/interactions.py and DDInter import data | Find the exact DDInter pair first. Record both DDInter IDs, their reviewed RxCUI mappings, severity, record URL and dataset attribution. Query the pair in either order. If absent, tell A and C immediately and agree on another documented pair. |
| C · Chart extraction and integration | backend/extraction.py and backend/main.py | Run one synthetic Macedonian note through the event model. Return medicine mentions, current-use status and exact source quotes. Connect the review endpoint using test doubles until A and B merge. |

### Agree on these interfaces before coding

- A supplies `resolve(name) -> ingredient RxCUI or unresolved`. Keep all external IDs as strings.
- B supplies `lookup(rxcui_a, rxcui_b) -> interaction record, no recorded pair, or outside coverage`. Return source URL and severity with a match.
- C supplies `extract(proposal_text, documents) -> proposed medicine name and patient mentions`. Each mention contains the raw name, taking/stopped/unknown status, document ID and quote.
- The HTTP entry point is `POST /review` with `case_id` and `proposal_text`. Support the existing `proposed_product_id` fixture for selector input as well. The [three response examples](demo-design/review-examples.json) describe the expected behavior. Add DDInter evidence to each covered interaction. Never load example answers at runtime.

### Integration order

1. **First 15 minutes:** agree on names and return fields. A tests with known aliases, B with a verified pair and C with the three dated notes. Keep the model key in the server environment.
2. **First hour:** merge one small change per person. Run one real paragraph through RxNav-backed mappings, DDInter and model extraction together. A tests stopped and uncertain cases. B checks both source links. C checks guest hosting and model connectivity early.
3. **Once that path works:** C adds the form and result view. A runs the held-out notes. B prepares source attribution and SOLUTION.md. Show “check failed” on model timeout and “outside coverage” on a missing mapping.
4. **Before 22:00:** run the deployed demo signed out, open both evidence links, submit the live URL and SOLUTION.md, then verify receipt. Aim for the first submission by 20:45.

### Git workflow

Use one shared remote, with short branches such as `feat/rxnav`, `feat/ddinter` and `feat/extraction`. Each teammate clones the shared repo, runs `git switch -c <branch>`, commits their first working example and opens a small pull request. One teammate checks the example before merging. Pull main before starting the next task. Keep fixtures synthetic and keys out of Git. This follows the short-branch approach in [GitHub Flow](https://docs.github.com/en/get-started/using-github/github-flow) and the ready-to-start task guidance in [Hackathon Guide](https://hackathon.guide/#cultivating-good-projects).
