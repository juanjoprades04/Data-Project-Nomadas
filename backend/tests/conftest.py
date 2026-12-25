"""Fixtures compartidas por todos los tests de la API.

Los tests trabajan contra una base de datos real (schema.sql + seed.sql) dentro de una
transacción que se deshace al final. Se saltan si no hay DATABASE_URL.

- `client`: entra como la administradora del seed (casi todos los tests).
- `anonimo`: sin sesión, para probar el login de verdad.
- `como("orientadora")` / `como("profe")`: para probar los permisos de cada rol.
"""

import os
import uuid

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.db import get_conn
from app.main import app
from app.sesion import Usuario, usuario_opcional


@pytest.fixture
def conn():
    """Conexión a la base de datos de prueba, para mirar lo que la API no enseña."""
    if not os.environ.get("DATABASE_URL"):
        pytest.skip("sin DATABASE_URL no hay base de datos")
    conn = psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()


@pytest.fixture
def anonimo(conn):
    def conn_de_test():
        # Dentro de la transacción del test, cada petición va en un savepoint: si falla
        # (p. ej. un 409), se deshace solo esa petición y el test puede seguir.
        with conn.transaction():
            yield conn

    app.dependency_overrides[get_conn] = conn_de_test
    try:
        # Transacción exterior que se deshace siempre: nada de un test llega a otro.
        # (Sin ella, el primer conn.transaction() abriría una transacción y haría COMMIT.)
        with conn.transaction(force_rollback=True):
            yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _usuario(conn, rol: str) -> Usuario:
    """Usuario del seed con ese rol. No crea sesión: el login se prueba en test_auth."""
    if rol == "profe":
        fila = conn.execute(
            "SELECT p.id, d.nombre, d.email FROM profe p "
            "JOIN privado.profe_datos_personales d ON d.profe_id = p.id WHERE p.codigo = 'P0005'"
        ).fetchone()
        return Usuario(uuid.uuid4(), "profe", fila["id"], fila["nombre"], fila["email"], "profe")
    fila = conn.execute(
        "SELECT id, nombre, email FROM miembro_equipo WHERE rol = %s ORDER BY email LIMIT 1",
        (rol,),
    ).fetchone()
    return Usuario(uuid.uuid4(), "equipo", fila["id"], fila["nombre"], fila["email"], rol)


@pytest.fixture
def como(anonimo, conn):
    """como("orientadora") devuelve el cliente con la sesión de alguien con ese rol."""

    def entrar(rol: str) -> TestClient:
        usuario = _usuario(conn, rol)
        app.dependency_overrides[usuario_opcional] = lambda: usuario
        return anonimo

    return entrar


@pytest.fixture
def client(como):
    return como("admin")
