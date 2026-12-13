# Vezilka Medication Review

During a short specialist visit, a doctor may have years of notes to read before prescribing a medicine. A drug prescribed last month might still be part of the patient's therapy, or a later discharge note might say it was stopped. This Macedonian-language assistant brings that distinction into the visit. It shows the doctor which medicine may interact with the proposal, the dated words in the chart that support the finding, and the interaction source.

**Vezilka AJ HACK · Challenge 6, Medicine.** Built by Стоби Флипс (Stobi Flips): Филип Георгиев, Мирон Илиески and Матеј Крстески. [Open the live demo](https://team58--ajhak.reporun.finki.net.mk/)

## Demo video

[![Watch the 27-second Vezilka demo](https://github.com/user-attachments/assets/1ba0f7cb-0cc9-4f99-8504-db750f32e583)

## How a review works

Qwen reads the clinical notes and quotes the evidence for each medication. Python checks the ingredients against DDInter and uses the documented medication status to decide which finding to show the doctor.

![Patient history and the current note flow through extraction, quote validation, ingredient resolution and interaction review before the doctor sees the evidence.](docs/diagrams/review-pipeline.svg)

<details>
<summary>Follow one review step by step</summary>

1. **Gather the notes.** The interface sends a patient ID and the doctor's current paragraph to `POST /review`. FastAPI attaches the encounter date and retrieves that patient's earlier notes through that date. Each visit has one free-text field, a date and a document ID. Symptoms, diagnoses, prescriptions and changes in therapy can appear together in either Cyrillic or Latin script.
2. **Read the clinical language.** Vezilka's hosted `qwen4-11` extracts the proposed medicine separately from existing medicines and diagnoses. It marks medication use as taking, stopped or unknown, and diagnoses as active, resolved or unknown. An old prescription alone leaves current use uncertain. Each finding carries a document ID and an exact quote. The backend validates the response structure and checks each quote against its source text.
3. **Identify the ingredients.** Reviewed aliases map local spellings and product names to ingredients in the demo catalog. For eligible unrecognized names the resolver queries RxNav. Only the medicine token is sent to the terminology service. Ambiguous or unsupported names leave the check incomplete.
4. **Check the pair.** Python uses the ingredient IDs to look up the proposed medicine and each charted medicine in a local SQLite extract of DDInter 2.0. It combines the recorded interaction with the latest evidence of use. This is why the same pair can produce three different findings in the examples above.
5. **Show the evidence.** The doctor can inspect the finding, the dated chart passage and the interaction source. Diagnoses provide context. The clinician makes the prescribing decision.

</details>

## Try the same prescription with three patients

Choose **Отвори го демото**, sign in using the demo details on the home page, select a patient under **Пациенти**, and click **Провери интеракции**. All three prepared examples propose clarithromycin. Look at what changes when the history of eplerenone use changes.

![The same clarithromycin proposal produces a warning for current eplerenone use, a stopped-therapy finding for discontinued use, and a confirmation request for uncertain use.](docs/diagrams/three-patient-examples.svg)

Open the chart evidence to read the original wording. Choose **Пробај со друг лек** to try another medicine from the demo catalog.

## Architecture

Prepared examples reuse a validated extraction when the note, history, model and extraction instructions match. Other review requests use Vezilka's LiteLLM endpoint. Both paths run the ingredient resolution and interaction check on the request.

![The web interface calls FastAPI, which loads the history, obtains a prepared or live extraction, resolves ingredients and queries local DDInter records.](docs/diagrams/backend-architecture.svg)

<details>
<summary>View component responsibilities and source files</summary>

| Component | Where to look | Responsibility |
| --- | --- | --- |
| Macedonian web interface | [static/](static/) | Home page, demo sign-in and review workspace, served by FastAPI as HTML, CSS and JavaScript. |
| Review API | [backend/main.py](backend/main.py) | Receives the draft, loads synthetic encounters into an in-memory SQLite database for the request and returns the review. |
| Evidence extraction | [backend/extraction.py](backend/extraction.py), [backend/demo_cases.py](backend/demo_cases.py) | Hosted model call, Pydantic validation, quote checks and prepared examples. |
| Ingredient resolution | [backend/ontology.py](backend/ontology.py), [backend/NormalizeDrug.py](backend/NormalizeDrug.py) | Map names and aliases to RxNorm ingredient identifiers. |
| Interaction review | [backend/review.py](backend/review.py), [backend/interactions.py](backend/interactions.py) | Combine current-use evidence with source records from the local interaction database. |

</details>

<details>
<summary>See how the interaction check handles uncertain use and missing data</summary>

![Interaction decisions depend on ingredient coverage, a recorded major interaction and the latest documented medication status.](docs/diagrams/interaction-decisions.svg)

</details>

## Data and coverage

- **Patient histories.** Three fictional Macedonian portfolios contain dated, free-text visits. The team adapted material from InfoBay AI Ltd.'s discharge-summary dataset into shorter synthetic narratives, following mentor feedback on how doctors type notes during a visit. [Patient fixtures](demo-design/demo.sql) · [Original dataset](https://huggingface.co/datasets/InfoBayAI/Clinical-Discharge-Summaries-Dataset) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
- **Interaction evidence.** The demo covers ten ingredients and 36 pairs classified as Major in the selected DDInter 2.0 snapshot. A result with no major alert applies only to this coverage. The prototype does not evaluate allergies, dosing or drug–disease interactions. [Source rows and import metadata](data/interactions/) · [DDInter 2.0 downloads](https://ddinter2.scbdd.com/download/) · [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)

<details>
<summary>Background on the synthetic note format</summary>

- **Moj Termin.** Public instructions describe a narrative field on referrals alongside a required coded diagnosis. The official specialist-report guide describes findings, assessment and advice for further treatment. The mentor described the relevant clinician entry as one freely typed paragraph. That is the demo's input model. The public guides do not establish the exact current layout for every specialist workflow. [Referral instructions, p. 4](https://www.zplrm.org.mk/wp-content/uploads/2013/10/Instrukcii-za-izbran-lekar.pdf#page=4) · [Specialist-report guidance, §2](https://portal.mdt.gov.mk/post-body-files/upatuvanje-na-pacientite-file-o06W.pdf#page=4)
- **Other clinical-note datasets.** MIMIC-IV-Note illustrates storing narrative notes with record identifiers and linking them to an encounter. ACI-Bench provides synthetic visit notes as a reference for visit-level content. Both inform the design. The demo uses its own synthetic records and takes the single-field layout from mentor feedback. [MIMIC-IV-Note](https://mimic.mit.edu/docs/iv/modules/note/) · [ACI-Bench paper](https://www.nature.com/articles/s41597-023-02487-3)

</details>

## Run locally

The deployment image uses Python 3.14. From the repository root:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

Open the [local demo](http://127.0.0.1:8000/) or [interactive API documentation](http://127.0.0.1:8000/docs). The server builds the interaction database on first startup if it is missing. The three prepared reviews work without a model key.

For live extraction, copy [.env.example](.env.example) to `.env`, enter the team's LiteLLM key as `VEZILKA_API_KEY`, then load the values in the shell **before** starting the server:

```sh
set -a
source .env
set +a
python -m uvicorn backend.main:app --reload
```

To exercise the API directly, send this body to `POST /review`:

```json
{"case_id":"SYN-001","encounter_text":"Предлагам кларитромицин."}
```

Run the backend checks with `python -m unittest discover -s tests`. See [TEAM_TASKS.md](TEAM_TASKS.md) for ownership and [AGENTS.md](AGENTS.md) for the review contract.

## Next steps

Evaluate extraction against a larger set of independently labelled notes, measuring missed medicines and incorrect current-use classifications separately. Expand verified drug-pair coverage and test the interface with doctors. The submission also proposes evaluating GLiNER for removing identifying details before model calls and exploring allergy and condition checks as separate future work.
