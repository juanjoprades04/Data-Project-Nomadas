"""Dependencias entre pasos: "este paso requiere aquel". Un paso queda bloqueado hasta
que todos sus requisitos estén hechos (o no apliquen).

Las reglas las pone la base de datos (trigger de schema.sql, R3): nada de círculos,
nada entre programas distintos ni de un paso consigo mismo. Su mensaje llega tal cual.
"""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from app.crud import borrar
from app.db import Conn

router = APIRouter(tags=["dependencias"])


class Requisito(BaseModel):
    requiere_paso_id: int


@router.get("/programas/{programa_id}/dependencias")
def listar_dependencias(conn: Conn, programa_id: int) -> list[dict]:
    """Todas las dependencias del programa, con el nombre de cada paso."""
    if conn.execute("SELECT 1 FROM programa WHERE id = %s", (programa_id,)).fetchone() is None:
        raise HTTPException(404, "Programa no encontrado")
    return conn.execute(
        """
        SELECT d.paso_id, p.nombre AS paso, d.requiere_paso_id, r.nombre AS requiere
        FROM paso_dependencia d
        JOIN paso p ON p.id = d.paso_id
        JOIN paso r ON r.id = d.requiere_paso_id
        WHERE p.programa_id = %s
        ORDER BY p.orden, r.orden
        """,
        (programa_id,),
    ).fetchall()


@router.post("/pasos/{paso_id}/dependencias", status_code=201)
def anadir_dependencia(conn: Conn, paso_id: int, datos: Requisito) -> dict:
    return conn.execute(
        """
        INSERT INTO paso_dependencia (paso_id, requiere_paso_id) VALUES (%s, %s)
        RETURNING paso_id, requiere_paso_id
        """,
        (paso_id, datos.requiere_paso_id),
    ).fetchone()


@router.delete("/pasos/{paso_id}/dependencias/{requiere_paso_id}", status_code=204)
def quitar_dependencia(conn: Conn, paso_id: int, requiere_paso_id: int) -> Response:
    clave = {"paso_id": paso_id, "requiere_paso_id": requiere_paso_id}
    if not borrar(conn, "paso_dependencia", clave):
        raise HTTPException(404, "Esa dependencia no existe")
    return Response(status_code=204)
