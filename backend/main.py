from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from .NormalizeDrug import normalize

app = FastAPI(title="Vezilka medication review")


@app.get("/health")
def health():
    return {"status": "ok"}


# Quick and dirty way to test the normalization
# go to /test?medicine=<MEDNAME>
@app.get("/test", response_class=HTMLResponse)
def test_normalize(medicine: str = "Lipitor"):
    result = normalize(medicine)
    html_content = f"""
    <html>
        <head>
            <title>Normalize Test</title>
        </head>
        <body>
            <h1>Normalization Result for "{medicine}"</h1>
            <pre>{result}</pre>
        </body>
    </html>
    """
    return HTMLResponse(content=html_content)