"""Recursos de una profe concreta: los que le tocan por su paso actual y los que el
equipo le ha asignado a mano, con una nota opcional ("mírate esto antes del jueves").
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.crud import borrar
from app.db import Conn
from app.sesion import UsuarioActual

router = APIRouter(prefix="/profes/{profe_id}/recursos", tags=["recursos de la profe"])


class Asignacion(BaseModel):
    nota: str | None = Field(default=None, max_length=1000)


def _profe_o_404(conn: Conn, profe_id: UUID) -> None:
    if conn.execute("SELECT 1 FROM profe WHERE id = %s", (profe_id,)).fetchone() is None:
        raise HTTPException(404, "Profe no encontrada")


@router.get("")
def recursos_de_la_profe(conn: Conn, profe_id: UUID) -> list[dict]:
    """Lo que ve la profe. `origen` dice por qué: 'asignado' (a mano, con su nota) o
    'paso' (es del paso en el que está ahora). Si un recurso está por las dos vías,
    sale una vez, como asignado."""
    _profe_o_404(conn, profe_id)
    return conn.execute(
        """
        SELECT * FROM (
            SELECT DISTINCT ON (r.id)
                   r.id, r.titulo, r.tipo, r.url, r.paso_id, x.origen, x.nota,
                   x.asignado_en, m.nombre AS asignado_por
            FROM (
                SELECT recurso_id, 'asignado' AS origen, nota, asignado_en, asignado_por
                FROM profe_recurso WHERE profe_id = %(id)s
                UNION ALL
                SELECT r.id, 'paso', NULL, NULL, NULL
                FROM v_panel_equipo v JOIN recurso r ON r.paso_id = v.paso_id
                WHERE v.profe_id = %(id)s
            ) x
            JOIN recurso r ON r.id = x.recurso_id
            LEFT JOIN miembro_equipo m ON m.id = x.asignado_por
            ORDER BY r.id, (x.origen = 'asignado') DESC
        ) t
        ORDER BY (origen = 'asignado') DESC, asignado_en DESC NULLS LAST, titulo
        """,
        {"id": profe_id},
    ).fetchall()


@router.put("/{recurso_id}")
def asignar_recurso(
    conn: Conn, usuario: UsuarioActual, profe_id: UUID, recurso_id: int, datos: Asignacion
) -> dict:
    """Asigna el recurso a la profe o, si ya lo tenía, cambia la nota. Quién lo asignó
    sale de la sesión y no cambia al editar la nota."""
    _profe_o_404(conn, profe_id)
    return conn.execute(
        """
        INSERT INTO profe_recurso (profe_id, recurso_id, nota, asignado_por)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (profe_id, recurso_id) DO UPDATE SET nota = EXCLUDED.nota
        RETURNING *
        """,
        (profe_id, recurso_id, datos.nota, usuario.id),
    ).fetchone()


@router.delete("/{recurso_id}", status_code=204)
def quitar_recurso(conn: Conn, profe_id: UUID, recurso_id: int) -> Response:
    """Quita la asignación a mano. Los recursos de su paso no se quitan desde aquí."""
    if not borrar(conn, "profe_recurso", {"profe_id": profe_id, "recurso_id": recurso_id}):
        raise HTTPException(404, "Ese recurso no estaba asignado a la profe")
    return Response(status_code=204)
