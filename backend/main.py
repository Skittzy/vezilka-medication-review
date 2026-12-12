from fastapi import FastAPI

app = FastAPI(title="Vezilka medication review")


@app.get("/health")
def health():
    return {"status": "ok"}
