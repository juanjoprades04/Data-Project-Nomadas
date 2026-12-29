"""Tests de permisos: sin sesión, profe, orientadora y administradora.

Los dos primeros recorren TODAS las rutas de la API: si alguien añade un router y se
olvida de protegerlo, fallan.
"""

import re

import pytest
from fastapi.routing import APIRoute

from app.main import app

PUBLICAS = {"/health", "/auth/login", "/auth/logout", "/auth/activar"}
SIN_ID = "00000000-0000-0000-0000-000000000000"


def _de_la_profe(ruta: str) -> bool:
    return ruta.startswith("/mi/")


def _rutas(excepto=(), profe=None):
    """Todas las rutas no públicas. profe=True: solo las /mi/...; False: sin ellas."""
    for ruta in app.routes:
        if not isinstance(ruta, APIRoute) or ruta.path in PUBLICAS | set(excepto):
            continue
        if profe is None or _de_la_profe(ruta.path) == profe:
            for metodo in ruta.methods:
                # Cualquier valor en los parámetros: el permiso se comprueba antes.
                yield metodo, re.sub(r"\{[^}]+\}", SIN_ID, ruta.path)


@pytest.mark.parametrize("metodo,ruta", sorted(set(_rutas())))
def test_sin_sesion_todo_da_401(anonimo, metodo, ruta):
    assert anonimo.request(metodo, ruta).status_code == 401


@pytest.mark.parametrize("metodo,ruta", sorted(set(_rutas(excepto={"/auth/yo"}, profe=False))))
def test_una_profe_no_entra_en_la_gestion(como, metodo, ruta):
    assert como("profe").request(metodo, ruta).status_code == 403


@pytest.mark.parametrize("rol", ["admin", "orientadora"])
@pytest.mark.parametrize("metodo,ruta", sorted(set(_rutas(profe=True))))
def test_el_equipo_no_entra_en_la_vista_de_la_profesora(como, rol, metodo, ruta):
    r = como(rol).request(metodo, ruta)
    assert r.status_code == 403 and "profes" in r.json()["detail"]


def test_lo_publico_no_pide_sesion(anonimo):
    assert anonimo.get("/health").status_code == 200
    assert anonimo.post("/auth/logout").status_code == 204


def _profe_id(cliente, codigo="P0005"):
    return next(p["id"] for p in cliente.get("/profes").json() if p["codigo"] == codigo)


def test_la_orientadora_ve_la_configuracion_pero_no_la_cambia(como):
    orientadora = como("orientadora")
    assert orientadora.get("/paises").status_code == 200
    assert orientadora.get("/equipo").status_code == 200
    r = orientadora.post("/paises", json={"codigo": "FI", "nombre": "Finlandia"})
    assert r.status_code == 403 and "administradora" in r.json()["detail"]
    assert orientadora.post("/equipo", json={"nombre": "X", "email": "x@x.es"}).status_code == 403
    assert orientadora.post("/analitica/recalcular-ritmos").status_code == 403


def test_la_orientadora_gestiona_a_las_profes(como):
    orientadora = como("orientadora")
    profe = _profe_id(orientadora)
    assert orientadora.patch(f"/profes/{profe}", json={"vive_en_destino": True}).status_code == 200
    r = orientadora.post(f"/profes/{profe}/asignaturas", json={"asignatura": "Inglés"})
    assert r.is_success
    assert orientadora.get("/analitica/resumen").status_code == 200
    assert orientadora.post(f"/profes/{profe}/invitacion").status_code == 201


def test_solo_una_administradora_invita_al_equipo(como):
    admin_id = next(m["id"] for m in como("admin").get("/equipo").json() if m["rol"] == "admin")
    assert como("orientadora").post(f"/equipo/{admin_id}/invitacion").status_code == 403
    assert como("admin").post(f"/equipo/{admin_id}/invitacion").status_code == 201


def test_la_administradora_cambia_la_configuracion(client):
    assert client.post("/paises", json={"codigo": "FI", "nombre": "Finlandia"}).status_code == 201
