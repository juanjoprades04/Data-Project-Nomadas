from fastapi import FastAPI

from app.routers import catalogo, profes

app = FastAPI(title="Profes Nómadas API")
app.include_router(catalogo.router)
app.include_router(profes.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
