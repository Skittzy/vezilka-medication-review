from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from .NormalizeDrug import normalize

from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI(title="Vezilka medication review")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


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
