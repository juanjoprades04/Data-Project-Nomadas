"""Conexión a PostgreSQL. Una conexión por petición: suficiente para el prototipo."""

import os
from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends
from psycopg.rows import dict_row


def database_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Falta la variable de entorno DATABASE_URL")
    return url


def get_conn() -> Iterator[psycopg.Connection]:
    """Dependencia de FastAPI: abre la conexión, hace commit si todo va bien."""
    with psycopg.connect(database_url(), row_factory=dict_row) as conn:
        yield conn


# Atajo para los endpoints: `conn: Conn` recibe una conexión por petición.
Conn = Annotated[psycopg.Connection, Depends(get_conn)]
