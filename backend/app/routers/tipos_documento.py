"""Tipos de documento (CV, guías docentes, C1 de inglés, Garda Vetting…).

Es el catálogo: qué documentos existen y cuánto tardan en caducar. Qué paso pide
cada uno va en documentos_requeridos.py, y los ficheros de cada profe, aparte.
Un tipo que ya pide algún paso o que ya tiene ficheros subidos no se borra (409).
"""

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.crud import actualizar, borrar
from app.db import Conn

router = APIRouter(prefix="/tipos-documento", tags=["tipos de documento"])

CODIGO = r"^[a-z0-9_]+$"


class TipoNuevo(BaseModel):
    codigo: str = Field(pattern=CODIGO, max_length=50)
    nombre: str = Field(min_length=1, max_length=200)
    caduca_en_dias: int | None = Field(
        default=None, gt=0, description="Días de validez desde su emisión; vacío si no caduca"
    )


class TipoCambios(BaseModel):
    codigo: str | None = Field(default=None, pattern=CODIGO, max_length=50)
    nombre: str | None = Field(default=None, min_length=1, max_length=200)
    caduca_en_dias: int | None = Field(default=None, gt=0)


@router.get("")
def listar_tipos(conn: Conn) -> list[dict]:
    """Todos los tipos, con cuántos pasos los piden y cuántos ficheros hay subidos."""
    return conn.execute(
        """
        SELECT t.*,
               (SELECT count(*) FROM paso_documento_requerido r
                 WHERE r.tipo_documento_id = t.id) AS pasos_que_lo_piden,
               (SELECT count(*) FROM documento d WHERE d.tipo_documento_id = t.id) AS subidos
        FROM tipo_documento t ORDER BY t.nombre
        """
    ).fetchall()


@router.post("", status_code=201)
def crear_tipo(conn: Conn, datos: TipoNuevo) -> dict:
    return conn.execute(
        """
        INSERT INTO tipo_documento (codigo, nombre, caduca_en_dias) VALUES (%s, %s, %s)
        RETURNING *
        """,
        (datos.codigo, datos.nombre, datos.caduca_en_dias),
    ).fetchone()


@router.patch("/{tipo_id}")
def editar_tipo(conn: Conn, tipo_id: int, datos: TipoCambios) -> dict:
    """Para quitar la caducidad, enviar {"caduca_en_dias": null}."""
    fila = actualizar(conn, "tipo_documento", {"id": tipo_id}, datos.model_dump(exclude_unset=True))
    if fila is None:
        raise HTTPException(404, "Tipo de documento no encontrado")
    return fila


@router.delete("/{tipo_id}", status_code=204)
def borrar_tipo(conn: Conn, tipo_id: int) -> Response:
    if not borrar(conn, "tipo_documento", {"id": tipo_id}):
        raise HTTPException(404, "Tipo de documento no encontrado")
    return Response(status_code=204)
