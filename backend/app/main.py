from fastapi import FastAPI

from app import errores
from app.routers import (
    analitica,
    asignaturas_profe,
    auth,
    datos_personales,
    dependencias,
    documentos_profe,
    documentos_requeridos,
    equipo,
    eventos,
    invitaciones,
    paises,
    pasos,
    profes,
    programas,
    recursos,
    recursos_profe,
    tipos_documento,
)

app = FastAPI(title="Profes Nómadas API")
errores.registrar(app)
app.include_router(auth.router)
app.include_router(paises.router)
app.include_router(programas.router)
app.include_router(pasos.router)
app.include_router(dependencias.router)
app.include_router(tipos_documento.router)
app.include_router(documentos_requeridos.router)
app.include_router(recursos.router)
app.include_router(recursos_profe.router)
app.include_router(equipo.router)
app.include_router(invitaciones.router)
app.include_router(profes.router)
app.include_router(asignaturas_profe.router)
app.include_router(datos_personales.router)
app.include_router(eventos.router)
app.include_router(documentos_profe.router)
app.include_router(analitica.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
