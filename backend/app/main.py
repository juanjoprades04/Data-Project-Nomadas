from fastapi import FastAPI

from app import errores
from app.routers import catalogo, paises, profes

app = FastAPI(title="Profes Nómadas API")
errores.registrar(app)
app.include_router(paises.router)
app.include_router(catalogo.router)
app.include_router(profes.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
