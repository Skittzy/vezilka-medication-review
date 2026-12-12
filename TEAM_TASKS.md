# Team tasks for the Vezilka demo

All three people start immediately in separate clones on `main`. Read only the checklist with your name first. The demo uses synthetic Macedonian notes. Diagnoses are shown as patient context. Only medicine pairs feed the interaction check.

## Issue 1 — Filip: Resolve medicine names with RxNav

**Edit only** `backend/ontology.py`, `data/ontology/`, `tests/test_ontology.py`.

- [ ] Start with spironolactone and eplerenone. Look up each active ingredient in RxNav and save its verified RxCUI as a string, with the source. Share the two names and IDs with Miron.
- [ ] Add reviewed Cyrillic, Latin, generic and local brand spellings for those medicines. Use the Macedonian register to verify brand-to-ingredient mappings.
- [ ] Implement `resolve(name)` returning a dictionary with `status` (resolved, ambiguous or unsupported) and `rxcui` (string or null). Ambiguous spellings need clinician confirmation.
- [ ] Test a generic name, a brand alias, mixed script and an unknown name. Done when the intended aliases resolve to the same verified ID and uncertain inputs stay unresolved.

## Issue 2 — Miron: Verify and query DDInter pairs

**Edit only** `backend/interactions.py`, `data/interactions/`, `tests/test_interactions.py`.

- [ ] Look for spironolactone + eplerenone in DDInter immediately. Save the actual record link, both DDInter IDs, supplied severity, source version or access date and attribution. If absent, tell everyone and agree on a documented pair before changing demo cases.
- [ ] Build the verified mapping from RxCUIs to DDInter IDs. Start the pair lookup with DDInter's own IDs while Filip works. Compare your final mapping with Filip's results.
- [ ] Build your own SQLite import from versioned source rows. Track which ingredients the subset covers. Commit import code and permitted attributed source rows. Generate the database locally so nobody merges binary database files.
- [ ] Implement `lookup(rxcui_a, rxcui_b)` returning a dictionary with `status` (match, no_recorded_pair or outside_coverage). Include the source URL and supplied severity on matches. Test both orders, an unmapped ID and an absent pair of covered ingredients.

## Issue 3 — Matej: Extract the chart and integrate the demo

**Edit only** `backend/extraction.py`, `backend/main.py`, `backend/static/`, `tests/test_extraction.py`, `tests/test_review.py`. Matej coordinates shared files below.

- [ ] Pass the complete current raw entry and dated prior raw entries to one server-side model call. Implement `extract(current_entry, prior_entries)` returning `proposed_medicine`, `medicines` and `diagnoses`. Follow the payload in README.md.
- [ ] For each mention return raw text, status, document ID and verbatim quote. Medicine statuses are taking, stopped or unknown. Diagnosis statuses are active, resolved or unknown. Preserve uncertain, historical and contradictory evidence. Keep an older prescription separate from evidence of current use, and keep any new proposal separate from existing therapy. Check quotes against the correct patient's note.
- [ ] Test active, stopped and unclear histories independently of Filip and Miron. Add one resolved diagnosis and one historical diagnosis with unclear current status. Keep expected answers in tests.
- [ ] Wire `POST /review` with `case_id` and `encounter_text`, using temporary test doubles in tests, then substitute the real functions. Resolve the proposed and historical medicine names, check the pairs, and combine the result with current-use evidence. Return diagnoses separately for display.
- [ ] Show the chart quote and DDInter source. Test clinician confirmation and model failure. Once the real backend passes, add the one-page UI and try the deployed app as a signed-out guest.

## Shared files and direct pushes to main

1. Each person starts in their own clone with `git switch main` and `git pull --ff-only origin main`. Create only files in your own list. Other teammates may read or import them.
2. For a shared change, post in the team chat: “I need to change [file or function signature] for [reason]. This affects [names].” Wait for acknowledgement from affected teammates. Matej applies agreed changes to dependencies, schema, shared fixtures, setup docs, agent instructions, deployment config and submission files. This includes `requirements.txt`, `demo-design/`, `README.md`, `AGENTS.md` and `SOLUTION.md`.
3. Finish one small task, run its tests, then run `git status --short`. Stage only your explicit paths with `git add <your-files>`, inspect `git diff --cached` and commit. With a clean working tree run `git pull --rebase origin main`, rerun affected tests and `git push origin main`.
4. If someone pushes first, repeat pull/rebase, test and push. If rebase reports a conflict, run `git rebase --abort` and coordinate with the file owner. Never force-push shared main. Direct pushes require the repo to allow them.
5. Share this file by committing it beside `AGENTS.md` in the team repo. Create three GitHub Issues using the three headings above as titles, paste each checklist into its issue and assign its owner. Add the issue number to commit messages. Close the issue when its checks pass. A link to this file in team chat is sufficient if time is short.
