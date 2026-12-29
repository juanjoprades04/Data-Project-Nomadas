from fastapi import FastAPI

from app import errores
from app.permisos import CONFIGURACION, EQUIPO, PROFE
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
    mi_datos,
    mi_documentos,
    mi_recorrido,
    mi_recursos,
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

# Sin sesión: solo el login (cada endpoint de auth decide).
app.include_router(auth.router)

# Configuración de los recorridos y equipo: el equipo lo ve, solo una administradora lo cambia.
CONFIGURACION_Y_EQUIPO = [
    paises,
    programas,
    pasos,
    dependencias,
    tipos_documento,
    documentos_requeridos,
    recursos,
    equipo,
]
# Seguimiento de las profes: cualquiera del equipo (admin u orientadora).
SEGUIMIENTO = [
    profes,
    asignaturas_profe,
    datos_personales,
    eventos,
    documentos_profe,
    recursos_profe,
    invitaciones,
    analitica,
]
for modulo in CONFIGURACION_Y_EQUIPO:
    app.include_router(modulo.router, dependencies=CONFIGURACION)
# Vista de la profesora (/mi/...): solo la profe con sesión, y solo lo suyo.
VISTA_PROFESORA = [
    mi_recorrido,
    mi_recursos,
    mi_documentos,
    mi_datos,
]
for modulo in SEGUIMIENTO:
    app.include_router(modulo.router, dependencies=EQUIPO)
for modulo in VISTA_PROFESORA:
    app.include_router(modulo.router, dependencies=PROFE)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
