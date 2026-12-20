from fastapi import FastAPI

app = FastAPI(title="Profes Nómadas API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
