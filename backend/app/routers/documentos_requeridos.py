"""Qué documentos pide cada paso (p. ej. "Papeles" pide título, notas, guías y C1).

Un solo PUT sirve para añadir un documento al paso o para cambiar si es obligatorio:
la operación es idempotente, repetirla deja lo mismo.
"""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from app.crud import borrar
from app.db import Conn

router = APIRouter(prefix="/pasos/{paso_id}/documentos", tags=["documentos requeridos"])


class Requerido(BaseModel):
    obligatorio: bool = True


def _paso_o_404(conn: Conn, paso_id: int) -> None:
    if conn.execute("SELECT 1 FROM paso WHERE id = %s", (paso_id,)).fetchone() is None:
        raise HTTPException(404, "Paso no encontrado")


@router.get("")
def listar_requeridos(conn: Conn, paso_id: int) -> list[dict]:
    _paso_o_404(conn, paso_id)
    return conn.execute(
        """
        SELECT t.id AS tipo_documento_id, t.codigo, t.nombre, t.caduca_en_dias, r.obligatorio
        FROM paso_documento_requerido r JOIN tipo_documento t ON t.id = r.tipo_documento_id
        WHERE r.paso_id = %s ORDER BY r.obligatorio DESC, t.nombre
        """,
        (paso_id,),
    ).fetchall()


@router.put("/{tipo_documento_id}")
def poner_requerido(conn: Conn, paso_id: int, tipo_documento_id: int, datos: Requerido) -> dict:
    """Añade el documento al paso o, si ya lo pedía, actualiza si es obligatorio."""
    _paso_o_404(conn, paso_id)
    return conn.execute(
        """
        INSERT INTO paso_documento_requerido (paso_id, tipo_documento_id, obligatorio)
        VALUES (%s, %s, %s)
        ON CONFLICT (paso_id, tipo_documento_id) DO UPDATE SET obligatorio = EXCLUDED.obligatorio
        RETURNING *
        """,
        (paso_id, tipo_documento_id, datos.obligatorio),
    ).fetchone()


@router.delete("/{tipo_documento_id}", status_code=204)
def quitar_requerido(conn: Conn, paso_id: int, tipo_documento_id: int) -> Response:
    clave = {"paso_id": paso_id, "tipo_documento_id": tipo_documento_id}
    if not borrar(conn, "paso_documento_requerido", clave):
        raise HTTPException(404, "Ese paso no pedía ese documento")
    return Response(status_code=204)
