"""Pasos de cada programa: crear, editar, reordenar y borrar.

Un paso con eventos o documentos de profes no se puede borrar (409): su historial
depende de él. Las dependencias entre pasos van en su propio router.
"""

from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.crud import actualizar, borrar
from app.db import Conn

router = APIRouter(tags=["pasos"])

Responsable = Literal["profe", "equipo", "profe_y_equipo", "externo"]
CODIGO = r"^[a-z0-9_]+$"


class PasoNuevo(BaseModel):
    codigo: str = Field(pattern=CODIGO, max_length=50)
    nombre: str = Field(min_length=1, max_length=100)
    descripcion: str | None = Field(default=None, max_length=2000)
    responsable: Responsable
    depende_de_externo: str | None = Field(
        default=None, max_length=200, description="p. ej. 'Teaching Council'"
    )


class PasoCambios(BaseModel):
    # El orden se cambia con PUT .../pasos/orden; el programa no se cambia.
    codigo: str | None = Field(default=None, pattern=CODIGO, max_length=50)
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    descripcion: str | None = Field(default=None, max_length=2000)
    responsable: Responsable | None = None
    depende_de_externo: str | None = Field(default=None, max_length=200)


class NuevoOrden(BaseModel):
    pasos: list[int] = Field(description="Ids de TODOS los pasos del programa, en el orden nuevo")


def _programa_o_404(conn: Conn, programa_id: int) -> None:
    if conn.execute("SELECT 1 FROM programa WHERE id = %s", (programa_id,)).fetchone() is None:
        raise HTTPException(404, "Programa no encontrado")


@router.get("/programas/{programa_id}/pasos")
def listar_pasos(conn: Conn, programa_id: int) -> list[dict]:
    _programa_o_404(conn, programa_id)
    return conn.execute(
        "SELECT * FROM paso WHERE programa_id = %s ORDER BY orden", (programa_id,)
    ).fetchall()


@router.post("/programas/{programa_id}/pasos", status_code=201)
def crear_paso(conn: Conn, programa_id: int, datos: PasoNuevo) -> dict:
    """Se añade al final del recorrido; para moverlo, PUT .../pasos/orden."""
    _programa_o_404(conn, programa_id)
    return conn.execute(
        """
        INSERT INTO paso (programa_id, codigo, nombre, descripcion, responsable,
                          depende_de_externo, orden)
        SELECT %(programa_id)s, %(codigo)s, %(nombre)s, %(descripcion)s, %(responsable)s,
               %(depende_de_externo)s, coalesce(max(orden), 0) + 1
        FROM paso WHERE programa_id = %(programa_id)s
        RETURNING *
        """,
        {"programa_id": programa_id, **datos.model_dump()},
    ).fetchone()


@router.put("/programas/{programa_id}/pasos/orden")
def reordenar_pasos(conn: Conn, programa_id: int, datos: NuevoOrden) -> list[dict]:
    """Recibe todos los pasos en el orden nuevo y los numera 1, 2, 3…"""
    _programa_o_404(conn, programa_id)
    actuales = {
        f["id"] for f in conn.execute("SELECT id FROM paso WHERE programa_id = %s", (programa_id,))
    }
    if len(datos.pasos) != len(set(datos.pasos)) or set(datos.pasos) != actuales:
        raise HTTPException(422, "Hay que enviar todos los pasos del programa, sin repetir")
    # Dos fases: UNIQUE (programa_id, orden) no deja intercambiar posiciones de golpe.
    # 1) se pasan a negativo (libres seguro) y 2) se les da su número definitivo.
    conn.execute("UPDATE paso SET orden = -orden WHERE programa_id = %s", (programa_id,))
    conn.execute(
        """
        UPDATE paso p SET orden = n.orden
        FROM unnest(%s::int[]) WITH ORDINALITY AS n(id, orden)
        WHERE p.id = n.id
        """,
        (datos.pasos,),
    )
    return listar_pasos(conn, programa_id)


@router.patch("/pasos/{paso_id}")
def editar_paso(conn: Conn, paso_id: int, datos: PasoCambios) -> dict:
    fila = actualizar(conn, "paso", {"id": paso_id}, datos.model_dump(exclude_unset=True))
    if fila is None:
        raise HTTPException(404, "Paso no encontrado")
    return fila


@router.delete("/pasos/{paso_id}", status_code=204)
def borrar_paso(conn: Conn, paso_id: int) -> Response:
    if not borrar(conn, "paso", {"id": paso_id}):
        raise HTTPException(404, "Paso no encontrado")
    return Response(status_code=204)
