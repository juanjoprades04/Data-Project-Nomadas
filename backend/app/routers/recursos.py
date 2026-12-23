"""Recursos del aula: vídeos, documentos y enlaces.

Un recurso con paso se le muestra a cada profe cuando está en ese paso ("asignación
automática"); uno sin paso es general. Asignarlo a mano a una profe concreta va en
recursos_profe.py.
"""

from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.crud import actualizar, borrar
from app.db import Conn

router = APIRouter(prefix="/recursos", tags=["recursos"])

TipoRecurso = Literal["video", "documento", "enlace"]
URL = r"^https?://\S+$"


class RecursoNuevo(BaseModel):
    titulo: str = Field(min_length=1, max_length=200)
    tipo: TipoRecurso
    url: str = Field(pattern=URL, max_length=2000)
    paso_id: int | None = Field(default=None, description="Vacío = recurso general")


class RecursoCambios(BaseModel):
    titulo: str | None = Field(default=None, min_length=1, max_length=200)
    tipo: TipoRecurso | None = None
    url: str | None = Field(default=None, pattern=URL, max_length=2000)
    paso_id: int | None = None  # null = dejarlo como recurso general


@router.get("")
def listar_recursos(
    conn: Conn, paso_id: int | None = None, programa_id: int | None = None
) -> list[dict]:
    """Recursos con su paso y programa, y a cuántas profes se han asignado a mano.
    Filtros: ?paso_id= (los de un paso) o ?programa_id= (los de sus pasos)."""
    return conn.execute(
        """
        SELECT r.*, p.nombre AS paso, p.programa_id,
               (SELECT count(*) FROM profe_recurso x WHERE x.recurso_id = r.id) AS asignaciones
        FROM recurso r LEFT JOIN paso p ON p.id = r.paso_id
        WHERE (%(paso_id)s::int IS NULL OR r.paso_id = %(paso_id)s)
          AND (%(programa_id)s::int IS NULL OR p.programa_id = %(programa_id)s)
        ORDER BY p.programa_id NULLS FIRST, p.orden NULLS FIRST, r.titulo
        """,
        {"paso_id": paso_id, "programa_id": programa_id},
    ).fetchall()


@router.post("", status_code=201)
def crear_recurso(conn: Conn, datos: RecursoNuevo) -> dict:
    return conn.execute(
        "INSERT INTO recurso (titulo, tipo, url, paso_id) VALUES (%s, %s, %s, %s) RETURNING *",
        (datos.titulo, datos.tipo, datos.url, datos.paso_id),
    ).fetchone()


@router.patch("/{recurso_id}")
def editar_recurso(conn: Conn, recurso_id: int, datos: RecursoCambios) -> dict:
    fila = actualizar(conn, "recurso", {"id": recurso_id}, datos.model_dump(exclude_unset=True))
    if fila is None:
        raise HTTPException(404, "Recurso no encontrado")
    return fila


@router.delete("/{recurso_id}", status_code=204)
def borrar_recurso(conn: Conn, recurso_id: int) -> Response:
    """Borra el recurso y, con él, sus asignaciones a profes (ON DELETE CASCADE)."""
    if not borrar(conn, "recurso", {"id": recurso_id}):
        raise HTTPException(404, "Recurso no encontrado")
    return Response(status_code=204)
