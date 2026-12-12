# Team ownership and handoff

The three components are integrated. Use the [README walkthrough](README.md) to run the same proposed prescription through all three histories, and [AGENTS.md](AGENTS.md) for the input and evidence contract.

| Owner | Files | What to verify after changes |
| --- | --- | --- |
| Filip · Medicine names | `backend/ontology.py`, `backend/NormalizeDrug.py`, ontology tests | Local Cyrillic and Latin aliases resolve to the intended ingredient. Uncertain names remain unresolved. Coordinate ingredient catalog changes with Miron. |
| Miron · Interaction data | `backend/interactions.py`, `data/interactions/`, `tests/test_interactions.py` | Pair order does not affect lookup. Preserve severity, source attribution and the distinction between a missing pair and an uncovered ingredient. |
| Matej · Extraction and integration | `backend/extraction.py`, `backend/demo_cases.py`, `backend/review.py`, `backend/main.py`, `static/`, extraction and review tests | Check exact quotes, dated status evidence, and both prepared and live extraction. Exercise active, stopped and uncertain histories through the same endpoint. |

Use the three prepared clarithromycin reviews as an integration check. If extraction instructions or patient notes change, revalidate the prepared examples. The fingerprint binds each saved extraction to its inputs.

## Shared files and direct pushes to main

1. Each person starts in their own clone with `git switch main` and `git pull --ff-only origin main`. Create only files in your own list. Other teammates may read or import them.
2. For a shared change, post in the team chat: “I need to change [file or function signature] for [reason]. This affects [names].” Wait for acknowledgement from affected teammates. Matej applies agreed changes to dependencies, schema, shared fixtures, setup docs, agent instructions, deployment config and submission files. This includes `requirements.txt`, `demo-design/`, `README.md`, `AGENTS.md` and `SOLUTION.md`.
3. Finish one small task, run its tests, then run `git status --short`. Stage only your explicit paths with `git add <your-files>`, inspect `git diff --cached` and commit. With a clean working tree run `git pull --rebase origin main`, rerun affected tests and `git push origin main`.
4. If someone pushes first, repeat pull/rebase, test and push. If rebase reports a conflict, run `git rebase --abort` and coordinate with the file owner. Never force-push shared main. Direct pushes require the repo to allow them.
