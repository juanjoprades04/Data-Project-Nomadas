"""Programas de cada país (crèche, primaria…). Uno con pasos o profes no se borra: se desactiva."""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.crud import actualizar, borrar
from app.db import Conn

router = APIRouter(prefix="/programas", tags=["programas"])

CODIGO = r"^[a-z0-9_]+$"  # minúsculas, números y _: 'primaria', 'creche'


class ProgramaNuevo(BaseModel):
    pais: str = Field(pattern=r"^[A-Za-z]{2}$", description="Código ISO del país, p. ej. IE")
    codigo: str = Field(pattern=CODIGO, max_length=50)
    nombre: str = Field(min_length=1, max_length=100)


class ProgramaCambios(BaseModel):
    # El país no se cambia: un programa de otro país es otro programa.
    codigo: str | None = Field(default=None, pattern=CODIGO, max_length=50)
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    activo: bool | None = None


_SELECT = """
    SELECT g.id, g.pais, g.codigo, g.nombre, g.activo,
           (SELECT count(*) FROM profe pr WHERE pr.programa_id = g.id) AS profes,
           coalesce(json_agg(json_build_object(
               'id', p.id, 'codigo', p.codigo, 'nombre', p.nombre, 'orden', p.orden)
               ORDER BY p.orden) FILTER (WHERE p.id IS NOT NULL), '[]') AS pasos
    FROM programa g LEFT JOIN paso p ON p.programa_id = g.id
"""


@router.get("")
def listar_programas(conn: Conn, pais: str | None = None) -> list[dict]:
    """Programas con sus pasos en orden. Con ?pais=IE, solo los de ese país."""
    return conn.execute(
        _SELECT + "WHERE %(pais)s::text IS NULL OR g.pais = upper(%(pais)s) "
        "GROUP BY g.id ORDER BY g.pais, g.id",
        {"pais": pais},
    ).fetchall()


@router.get("/{programa_id}")
def ver_programa(conn: Conn, programa_id: int) -> dict:
    fila = conn.execute(_SELECT + "WHERE g.id = %s GROUP BY g.id", (programa_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Programa no encontrado")
    return fila


@router.post("", status_code=201)
def crear_programa(conn: Conn, datos: ProgramaNuevo) -> dict:
    return conn.execute(
        "INSERT INTO programa (pais, codigo, nombre) VALUES (upper(%s), %s, %s) RETURNING *",
        (datos.pais, datos.codigo, datos.nombre),
    ).fetchone()


@router.patch("/{programa_id}")
def editar_programa(conn: Conn, programa_id: int, datos: ProgramaCambios) -> dict:
    fila = actualizar(conn, "programa", {"id": programa_id}, datos.model_dump(exclude_unset=True))
    if fila is None:
        raise HTTPException(404, "Programa no encontrado")
    return fila


@router.delete("/{programa_id}", status_code=204)
def borrar_programa(conn: Conn, programa_id: int) -> Response:
    if not borrar(conn, "programa", {"id": programa_id}):
        raise HTTPException(404, "Programa no encontrado")
    return Response(status_code=204)
