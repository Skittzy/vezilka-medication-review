import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, ConfigDict, Field
from requests import RequestException

from data.interactions.import_data import DATABASE, build
from .extraction import Entry, Extraction, ExtractionError, Medicine, extract
from .NormalizeDrug import normalize
from .review import check_interactions

ROOT = Path(__file__).resolve().parent.parent


@asynccontextmanager
async def lifespan(app):
    if not DATABASE.exists():
        build()
    yield


app = FastAPI(title="Vezilka medication review", lifespan=lifespan)

app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
templates = Jinja2Templates(directory=str(ROOT / "templates"))


@app.get("/", response_class=FileResponse, include_in_schema=False)
def demo():
    return FileResponse(ROOT / "static" / "demo.html", media_type="text/html")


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


class Resolution(BaseModel):
    status: Literal["resolved", "ambiguous", "unsupported"]
    rxcui: str | None


class DatedMedicine(Medicine):
    entry_date: date


class Finding(BaseModel):
    outcome: Literal["conflict", "needs_confirmation", "stopped", "no_major_alert",
                     "ambiguous", "unsupported", "outside_coverage"]
    medicine: Resolution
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
    current_entry: Entry
    prior_entries: list[Entry]


@app.post("/review", response_model=ReviewResponse)
def review(request: ReviewRequest):
    """Review a synthetic encounter against the covered Major DDInter pairs."""
    # The small synthetic fixture is loaded afresh so local requests share no state.
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript((ROOT / "demo-design" / "demo.sql").read_text(encoding="utf-8"))
        case = connection.execute(
            "SELECT encounter_date FROM demo_case WHERE id = ?", (request.case_id,)
        ).fetchone()
        if case is None:
            raise HTTPException(status_code=404, detail="Unknown synthetic case.")
        documents = connection.execute(
            """SELECT id, document_date, text_mk FROM document
               WHERE case_id = ? AND document_date <= ?
               ORDER BY document_date, id""",
            (request.case_id, case[0]),
        ).fetchall()
    finally:
        connection.close()

    current = Entry(
        document_id=f"draft-{uuid4().hex}",
        entry_date=case[0],
        text=request.encounter_text,
    )
    prior = [
        Entry(document_id=row[0], entry_date=row[1], text=row[2])
        for row in documents
    ]
    try:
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
        current_entry=current,
        prior_entries=prior,
    )
