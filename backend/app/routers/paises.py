"""Países a los que se lleva profes. Un país con programas no se borra: se desactiva."""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, field_validator

from app.crud import actualizar, borrar
from app.db import Conn

router = APIRouter(prefix="/paises", tags=["países"])


class PaisNuevo(BaseModel):
    codigo: str = Field(pattern=r"^[A-Za-z]{2}$", description="ISO 3166-1 alfa-2, p. ej. FI")
    nombre: str = Field(min_length=1, max_length=100)

    @field_validator("codigo")
    @classmethod
    def a_mayusculas(cls, v: str) -> str:
        return v.upper()


class PaisCambios(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    activo: bool | None = None


@router.get("")
def listar_paises(conn: Conn) -> list[dict]:
    """Todos los países, activos o no, con cuántos programas tiene cada uno."""
    return conn.execute(
        """
        SELECT pa.codigo, pa.nombre, pa.activo, count(g.id) AS programas
        FROM pais pa LEFT JOIN programa g ON g.pais = pa.codigo
        GROUP BY pa.codigo ORDER BY pa.nombre
        """
    ).fetchall()


@router.post("", status_code=201)
def crear_pais(conn: Conn, datos: PaisNuevo) -> dict:
    return conn.execute(
        "INSERT INTO pais (codigo, nombre) VALUES (%s, %s) RETURNING *",
        (datos.codigo, datos.nombre),
    ).fetchone()


@router.patch("/{codigo}")
def editar_pais(conn: Conn, codigo: str, datos: PaisCambios) -> dict:
    fila = actualizar(
        conn, "pais", {"codigo": codigo.upper()}, datos.model_dump(exclude_unset=True)
    )
    if fila is None:
        raise HTTPException(404, "País no encontrado")
    return fila


@router.delete("/{codigo}", status_code=204)
def borrar_pais(conn: Conn, codigo: str) -> Response:
    if not borrar(conn, "pais", {"codigo": codigo.upper()}):
        raise HTTPException(404, "País no encontrado")
    return Response(status_code=204)
