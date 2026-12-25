"""Fixtures compartidas por todos los tests de la API.

Los tests que usan `client` trabajan contra una base de datos real (schema.sql + seed.sql)
dentro de una transacción que se deshace al final. Se saltan si no hay DATABASE_URL.
"""

import os

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.db import get_conn
from app.main import app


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
def client(conn):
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
