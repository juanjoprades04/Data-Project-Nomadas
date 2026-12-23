"""Catálogo de recorridos: programas y sus pasos."""

from fastapi import APIRouter

from app.db import Conn

router = APIRouter(tags=["catálogo"])


@router.get("/programas")
def listar_programas(conn: Conn) -> list[dict]:
    """Programas con sus pasos en orden (para filtros y formularios)."""
    return conn.execute(
        """
        SELECT g.id, g.codigo, g.nombre,
               coalesce(json_agg(json_build_object(
                   'id', p.id, 'codigo', p.codigo, 'nombre', p.nombre, 'orden', p.orden)
                   ORDER BY p.orden) FILTER (WHERE p.id IS NOT NULL), '[]') AS pasos
        FROM programa g LEFT JOIN paso p ON p.programa_id = g.id
        GROUP BY g.id ORDER BY g.id
        """
    ).fetchall()
