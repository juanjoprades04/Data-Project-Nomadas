"""Asignaturas para las que se registra la profe (p. ej. en secundaria el Teaching
Council registra por materias: Matemáticas, Biología…). No son las de su carrera:
las guías docentes de la carrera son documentos y van con los documentos.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import AfterValidator, BaseModel, Field

from app.crud import borrar
from app.db import Conn

router = APIRouter(prefix="/profes/{profe_id}/asignaturas", tags=["asignaturas de la profe"])


def _limpiar(texto: str) -> str:
    """'  matemáticas   aplicadas ' -> 'Matemáticas aplicadas': así no hay duplicados
    que solo se diferencian en espacios o en la primera mayúscula."""
    limpio = " ".join(texto.split())
    if not limpio:
        raise ValueError("La asignatura no puede estar vacía")
    return limpio[0].upper() + limpio[1:]


Asignatura = Annotated[str, Field(max_length=100), AfterValidator(_limpiar)]


class AsignaturaNueva(BaseModel):
    asignatura: Asignatura


def _profe_o_404(conn: Conn, profe_id: UUID) -> None:
    if conn.execute("SELECT 1 FROM profe WHERE id = %s", (profe_id,)).fetchone() is None:
        raise HTTPException(404, "Profe no encontrada")


@router.get("")
def listar_asignaturas(conn: Conn, profe_id: UUID) -> list[str]:
    _profe_o_404(conn, profe_id)
    filas = conn.execute(
        "SELECT asignatura FROM profe_asignatura WHERE profe_id = %s ORDER BY asignatura",
        (profe_id,),
    )
    return [f["asignatura"] for f in filas]


@router.post("", status_code=201)
def anadir_asignatura(conn: Conn, profe_id: UUID, datos: AsignaturaNueva) -> dict:
    _profe_o_404(conn, profe_id)
    return conn.execute(
        "INSERT INTO profe_asignatura (profe_id, asignatura) VALUES (%s, %s) RETURNING *",
        (profe_id, datos.asignatura),
    ).fetchone()


@router.delete("/{asignatura}", status_code=204)
def quitar_asignatura(conn: Conn, profe_id: UUID, asignatura: str) -> Response:
    """La asignatura va en la URL codificada (p. ej. 'Lengua%20inglesa')."""
    if not borrar(conn, "profe_asignatura", {"profe_id": profe_id, "asignatura": asignatura}):
        raise HTTPException(404, "La profe no tenía esa asignatura")
    return Response(status_code=204)
