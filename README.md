# Vezilka medication review

A hackathon prototype for checking a proposed medicine against current therapy in synthetic Macedonian patient notes. RxNav supplies ingredient mappings and DDInter supplies interaction records. Start the backend locally:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --reload
```

Set `VEZILKA_API_KEY` in the server environment before starting Uvicorn. The app builds the local interaction database on first startup. Open http://127.0.0.1:8000/docs and try `POST /review` with a synthetic entry:

```json
{"case_id":"SYN-001","encounter_text":"Предлагам кларитромицин."}
```

Repeat with `SYN-002` and `SYN-003` to review the same proposal against different histories. Each finding links the medicine's dated evidence to the source document and includes the DDInter record when available. The alert threshold is Major across the ten covered ingredients. An incomplete check can include a confirmed conflict alongside unresolved medicines.

## What the AI receives

Each visit contributes one raw text field (поле). The clinician types whatever is relevant in the same box, including symptoms, what the patient said, diagnoses, treatment changes, and any duration or follow-up they choose to write. Earlier visits are stored as individual raw entries. The case carries an encounter date, and each stored entry has its own ID and date. Use the raw paragraph without splitting it into headings or supplying prefilled diagnoses and medicines.

The `POST /review` request carries `case_id` and `encounter_text`. The backend attaches the current draft's source ID and date, loads earlier entries for that case, and sends the model this shape:

```json
{
  "current_entry": {
    "document_id": "current-draft",
    "entry_date": "2026-12-08",
    "text": "На контрола, се заморува при одење. Разгледувам да препишам спиронолактон."
  },
  "prior_entries": [
    {
      "document_id": "SYN-001-2",
      "entry_date": "2026-12-02",
      "text": "Пациентот е на контрола по отпуст, вели полесно дише и помалку му отекуваат нозете. Редовно зема еплереон 25 мг наутро. Хронична срцева слабост и ХББ 3а, контрола на К и креатинин."
    }
  ]
}
```

The example shows one prior entry for brevity. Send all relevant prior entries for the selected case, with their original wording and dates. Extract the proposed medicine separately from existing therapy. A sentence such as „Препишувам еплеренон“ documents a prescription on that visit. For current use, look for an explicit report, a documented continuation or a discontinuation. Treat a plan to continue as a plan and surface uncertainty if actual use is unclear. Older prescribing text alone leaves current use unknown. For each finding, return the source ID and an exact quote. Diagnoses provide context. Python normalizes names through RxNav mappings and checks medicine pairs against verified DDInter records.

## Team ownership

Filip owns ontology resolution, Miron owns the interaction lookup, and Matej owns encounter extraction and integration. The named checklists, file boundaries and direct-to-main workflow live in [TEAM_TASKS.md](TEAM_TASKS.md). See [AGENTS.md](AGENTS.md) for the complete review contract.

## Synthetic histories and sources

The three fictional histories now span multiple encounters. The fixtures include a short prescription with no start date, a later report of regular use, a later documented stop, and a case where a prior prescription and a later note leave use uncertain. They preserve Cyrillic, Latin and mixed spellings. The team adapted material from InfoBay AI Ltd.'s discharge-summary dataset into shorter synthetic visit narratives. Its card lists CC BY 4.0. [SQLite fixture](demo-design/demo.sql) · [Review examples](demo-design/review-examples.json) · [InfoBay AI dataset](https://huggingface.co/datasets/InfoBayAI/Clinical-Discharge-Summaries-Dataset) · [License](https://creativecommons.org/licenses/by/4.0/)

- **Moj Termin.** Public instructions describe a narrative field on referrals alongside a required coded diagnosis. The official specialist-report guide describes findings, assessment and advice for further treatment. The mentor described the relevant clinician entry as one freely typed paragraph. That is the demo's input model. The public guides do not establish the exact current layout for every specialist workflow. [Referral instructions, p. 4](https://www.zplrm.org.mk/wp-content/uploads/2013/10/Instrukcii-za-izbran-lekar.pdf#page=4) · [Specialist-report guidance, §2](https://portal.mdt.gov.mk/post-body-files/upatuvanje-na-pacientite-file-o06W.pdf#page=4)
- **Other clinical-note datasets.** MIMIC-IV-Note illustrates storing narrative notes with record identifiers and linking them to an encounter. ACI-Bench provides synthetic visit notes as a reference for visit-level content. Both inform the design. The demo uses its own synthetic records and takes the single-field layout from mentor feedback. [MIMIC-IV-Note](https://mimic.mit.edu/docs/iv/modules/note/) · [ACI-Bench paper](https://www.nature.com/articles/s41597-023-02487-3)

### Jury examples

Open http://127.0.0.1:8000/ for the jury walkthrough. Select **Отвори го демото** and follow the two-step sign-in using the public credentials shown on the home page. The workspace starts with a prepared note. Click **Провери интеракции**, then switch cases under **Пациенти** to compare active, stopped and uncertain eplerenone use. Select **Пробај со друг лек** to choose an ingredient from the demo catalog. The demo inserts the choice into a prepared synthetic note.

The prepared examples ship with validated Qwen extractions in `demo-design/demo-presets.json`. Both paths run the medicine resolution and DDInter lookup on each request. If the note, portfolio, model or extraction instructions change, the exact input fingerprint changes and the review uses live extraction. The prepared examples work without a VEZILKA API key.

Interaction records are attributed to [DDInter 2.0](https://ddinter2.scbdd.com/) under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The demo uses a selected subset.
