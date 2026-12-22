"""Tests de la API de gestión contra una base de datos real (schema.sql + seed.sql).

Se saltan si no hay DATABASE_URL. En la CI los lanza el job `api`.
Cada test trabaja dentro de una transacción que se deshace al final.
"""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.db import get_conn
from app.main import app

pytestmark = pytest.mark.skipif(
    not os.environ.get("DATABASE_URL"), reason="sin DATABASE_URL no hay base de datos"
)


@pytest.fixture
def client():
    conn = psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)

    def conn_de_test():
        yield conn  # sin commit: todo se deshace en el rollback

    app.dependency_overrides[get_conn] = conn_de_test
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        conn.rollback()
        conn.close()


def test_listar_programas(client):
    programas = client.get("/programas").json()
    assert {p["codigo"] for p in programas} == {"creche", "primaria", "secundaria"}
    assert all(len(p["pasos"]) == 6 for p in programas)


def test_listar_profes_y_filtrar(client):
    profes = client.get("/profes").json()
    assert any(p["codigo"] == "P0417" for p in profes)
    solo_creche = client.get("/profes", params={"programa": "creche"}).json()
    assert all(p["programa"] == "creche" for p in solo_creche)


def test_alta_con_codigo_automatico(client):
    r = client.post("/profes", json={"programa": "creche"})
    assert r.status_code == 201
    nueva = r.json()
    assert nueva["codigo"].startswith("P")

    ficha = client.get(f"/profes/{nueva['id']}").json()
    assert ficha["programa"] == "creche"
    assert ficha["estado"] == "activa"
    assert [p["estado"] for p in ficha["pasos"]] == ["pendiente"] * 6


def test_alta_programa_desconocido(client):
    assert client.post("/profes", json={"programa": "universidad"}).status_code == 422


def test_alta_codigo_repetido(client):
    r = client.post("/profes", json={"programa": "primaria", "codigo": "P0417"})
    assert r.status_code == 409


def test_registrar_paso_y_cambiar_estado(client):
    nueva = client.post("/profes", json={"programa": "creche"}).json()
    ficha = client.get(f"/profes/{nueva['id']}").json()
    primer_paso = ficha["pasos"][0]

    r = client.post(
        f"/profes/{nueva['id']}/eventos", json={"paso_id": primer_paso["id"], "estado": "hecho"}
    )
    assert r.status_code == 201
    assert r.json()["fecha_real"] is not None

    ficha = client.get(f"/profes/{nueva['id']}").json()
    assert ficha["pasos"][0]["estado"] == "hecho"
    assert len(ficha["eventos"]) == 1

    r = client.patch(f"/profes/{nueva['id']}", json={"estado": "pausada"})
    assert r.json()["estado"] == "pausada"


def test_paso_de_otro_programa(client):
    nueva = client.post("/profes", json={"programa": "creche"}).json()
    primaria = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    r = client.post(
        f"/profes/{nueva['id']}/eventos",
        json={"paso_id": primaria["pasos"][0]["id"], "estado": "en_curso"},
    )
    assert r.status_code == 422


def test_profe_inexistente(client):
    r = client.get("/profes/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404
