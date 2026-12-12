import sqlite3
from pathlib import Path
from uuid import uuid4
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from .extraction import Entry, Extraction, ExtractionError, extract

ROOT = Path(__file__).resolve().parent.parent

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from .NormalizeDrug import normalize

from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI(title="Vezilka medication review")

app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")
templates = Jinja2Templates(directory=str(ROOT / "templates"))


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


class ReviewResponse(BaseModel):
    case_id: str
    outcome: Literal["extraction_complete"] = "extraction_complete"
    interaction_check: Literal["pending_integration"] = "pending_integration"
    extraction: Extraction
    current_entry: Entry
    prior_entries: list[Entry]


@app.post("/review", response_model=ReviewResponse)
def review(request: ReviewRequest):
    """Extract chart evidence while the interaction service is being integrated."""
    # The small synthetic fixture is loaded afresh so local requests share no state.
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript((ROOT / "demo-design" / "demo.sql").read_text())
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
    except ExtractionError as error:
        raise HTTPException(
            status_code=503,
            detail={"outcome": "check_failed", "message": str(error)},
        ) from None
    return ReviewResponse(
        case_id=request.case_id,
        extraction=result,
        current_entry=current,
        prior_entries=prior,
    )
