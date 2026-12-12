import secrets
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qs
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field
from requests import RequestException

from data.interactions.import_data import DATABASE, build
from .demo_cases import PREPARED_DRAFT_ID, load_presets, prepared_extraction
from .extraction import Entry, Extraction, ExtractionError, Medicine, extract, validate_evidence
from .NormalizeDrug import normalize
from .ontology import ALIASES, formulary
from .review import check_interactions

ROOT = Path(__file__).resolve().parent.parent


@asynccontextmanager
async def lifespan(app):
    if not DATABASE.exists():
        build()
    yield


app = FastAPI(title="Vezilka medication review", lifespan=lifespan)


@app.get("/static/demo.html", include_in_schema=False)
def old_demo_url():
    return RedirectResponse("/demo")


app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
templates = Jinja2Templates(directory=str(ROOT / "templates"))


@app.get("/", response_class=FileResponse, include_in_schema=False)
def homepage():
    return FileResponse(ROOT / "static" / "home.html")


# A public, session-only demo gate for the single-worker hackathon deployment.
DEMO_SESSION = secrets.token_urlsafe(32)


@app.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(ROOT / "static" / "login.html")


@app.post("/login", include_in_schema=False)
async def login(request: Request):
    fields = parse_qs((await request.body()).decode("utf-8", errors="replace"))
    if fields.get("username") != ["admin"] or fields.get("password") != ["Admin123"]:
        return RedirectResponse("/login?error=1", status_code=303)
    response = RedirectResponse("/demo?welcome=1", status_code=303)
    response.set_cookie(
        "vezilka_demo",
        DEMO_SESSION,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )
    return response


@app.get("/demo", include_in_schema=False)
def demo(request: Request):
    if request.cookies.get("vezilka_demo") != DEMO_SESSION:
        return RedirectResponse("/login", status_code=303)
    return FileResponse(ROOT / "static" / "demo.html", headers={"Cache-Control": "no-store"})


@app.post("/logout", include_in_schema=False)
def logout():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie("vezilka_demo")
    return response


@app.get("/health")
def health():
    return {"status": "ok"}


# Quick and dirty way to test the normalization
# go to /test?medicine=<MEDNAME>
@app.get("/test", response_class=HTMLResponse)
def test_normalize(request: Request, medicine: str = "Lipitor"):
    result = normalize(medicine)
    return templates.TemplateResponse(
        request=request,
        name="test_normalize.html",
        context={"medicine": medicine, "result": result}
    )


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1, max_length=100, pattern=r"\S")
    encounter_text: str = Field(min_length=1, max_length=20000, pattern=r"\S")


class DemoScenario(ReviewRequest):
    title: str


@app.get("/demo-scenarios", response_model=list[DemoScenario])
def demo_scenarios():
    return [
        DemoScenario(
            case_id=item["case_id"], encounter_text=item["encounter_text"], title=item["title"],
        )
        for item in load_presets()["scenarios"]
    ]


class PatientSummary(BaseModel):
    diagnoses: list[str]
    medicines: dict[str, Literal["taking", "stopped", "unknown"]]


@app.get("/demo-patients", response_model=dict[str, PatientSummary], include_in_schema=False)
def demo_patients():
    summaries = {}
    for item in load_presets()["scenarios"]:
        case_id = item["case_id"]
        current, prior = load_encounter(case_id, item["encounter_text"], PREPARED_DRAFT_ID)
        result = Extraction.model_validate(item["extraction"])
        validate_evidence(result, current, prior)
        dates = {entry.document_id: entry.entry_date for entry in prior}
        diagnoses = {}
        for diagnosis in sorted(
            (entry for entry in result.diagnoses if entry.document_id in dates),
            key=lambda entry: dates[entry.document_id],
            reverse=True,
        ):
            diagnoses.setdefault(diagnosis.name.casefold(), diagnosis)
        medicine_dates = {}
        medicines = {}
        for medicine in result.medicines:
            if medicine.document_id not in dates:
                continue
            name = medicine.name.casefold()
            name = ALIASES.get(name, name)
            entry_date = dates[medicine.document_id]
            if name not in medicine_dates or entry_date > medicine_dates[name]:
                medicines[name] = medicine.status
                medicine_dates[name] = entry_date
            elif entry_date == medicine_dates[name] and medicines[name] != medicine.status:
                medicines[name] = "unknown"
        summaries[case_id] = PatientSummary(
            diagnoses=[entry.name for entry in diagnoses.values() if entry.status == "active"],
            medicines=medicines,
        )
    return summaries


@app.get("/demo-medicines", response_model=list[str], include_in_schema=False)
def demo_medicines():
    return sorted(formulary(), key=str.casefold)


class Resolution(BaseModel):
    status: Literal["resolved", "ambiguous", "unsupported"]
    rxcui: str | None


class DatedMedicine(Medicine):
    entry_date: date


class Finding(BaseModel):
    outcome: Literal["conflict", "needs_confirmation", "stopped", "no_major_alert",
                     "ambiguous", "unsupported", "outside_coverage"]
    medicine: Resolution
    ingredient_name: str | None = None
    current_use: Literal["taking", "stopped", "unknown"] | None = None
    evidence: list[DatedMedicine]
    interaction: dict[str, str] | None


class ReviewResponse(BaseModel):
    case_id: str
    outcome: Literal["conflict", "needs_confirmation", "stopped", "no_major_alert",
                     "ambiguous", "unsupported", "outside_coverage", "no_proposal",
                     "no_existing_medicines"]
    interaction_check: Literal["complete", "incomplete"]
    proposal_resolution: Resolution | None
    findings: list[Finding]
    extraction: Extraction
    extraction_source: Literal["cached", "live"]
    current_entry: Entry
    prior_entries: list[Entry]


def load_encounter(case_id: str, encounter_text: str, draft_id: str) -> tuple[Entry, list[Entry]]:
    # The small synthetic fixture is loaded afresh so local requests share no state.
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript((ROOT / "demo-design" / "demo.sql").read_text(encoding="utf-8"))
        case = connection.execute(
            "SELECT encounter_date FROM demo_case WHERE id = ?", (case_id,)
        ).fetchone()
        if case is None:
            raise HTTPException(status_code=404, detail="Unknown synthetic case.")
        documents = connection.execute(
            """SELECT id, document_date, text_mk FROM document
               WHERE case_id = ? AND document_date <= ?
               ORDER BY document_date, id""",
            (case_id, case[0]),
        ).fetchall()
    finally:
        connection.close()

    current = Entry(
        document_id=draft_id,
        entry_date=case[0],
        text=encounter_text,
    )
    prior = [
        Entry(document_id=row[0], entry_date=row[1], text=row[2])
        for row in documents
    ]
    return current, prior


@app.post("/review", response_model=ReviewResponse)
def review(request: ReviewRequest):
    """Review a synthetic encounter against the covered Major DDInter pairs."""
    current, prior = load_encounter(request.case_id, request.encounter_text, f"draft-{uuid4().hex}")
    try:
        result = prepared_extraction(request.case_id, current, prior)
        extraction_source = "cached"
        if result is None:
            extraction_source = "live"
            result = extract(
                current.model_dump(mode="json"),
                [entry.model_dump(mode="json") for entry in prior],
            )
        check = check_interactions(result.model_dump(), {
            entry.document_id: entry.entry_date for entry in [current, *prior]
        })
    except ExtractionError as error:
        raise HTTPException(
            status_code=503,
            detail={"outcome": "check_failed", "message": str(error)},
        ) from None
    except (RequestException, sqlite3.Error, OSError, ValueError, KeyError, TypeError):
        raise HTTPException(status_code=503, detail={
            "outcome": "check_failed", "message": "Could not complete the terminology or interaction lookup."
        }) from None
    incomplete = {"ambiguous", "unsupported", "outside_coverage", "no_proposal",
                  "needs_confirmation", "no_existing_medicines"}
    partial = check["outcome"] in incomplete or any(
        item["outcome"] in incomplete for item in check["findings"]
    )
    return ReviewResponse(
        **check,
        interaction_check="incomplete" if partial else "complete",
        case_id=request.case_id,
        extraction=result,
        extraction_source=extraction_source,
        current_entry=current,
        prior_entries=prior,
    )
