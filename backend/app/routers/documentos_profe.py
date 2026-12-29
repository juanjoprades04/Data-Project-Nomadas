"""Documentos de la profe en la gestión: subir, listar, descargar, revisar y borrar.
Las reglas comunes (formatos, 10 MB, Cloud Storage) están en app/documentos.py.
"""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field

from app import almacenamiento, documentos
from app.crud import actualizar
from app.db import Conn
from app.sesion import UsuarioActual

router = APIRouter(prefix="/profes/{profe_id}/documentos", tags=["documentos de la profe"])

EstadoDocumento = Literal["subido", "en_revision", "aprobado", "rechazado"]


class Revision(BaseModel):
    estado: EstadoDocumento | None = None
    comentario_revision: str | None = Field(default=None, max_length=1000)
    fecha_emision: date | None = None
    paso_id: int | None = None


def _profe_o_404(conn: psycopg.Connection, profe_id: UUID) -> dict:
    fila = conn.execute("SELECT id, programa_id FROM profe WHERE id = %s", (profe_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Profe no encontrada")
    return fila


@router.get("")
def listar_documentos(conn: Conn, profe_id: UUID) -> list[dict]:
    """Sus documentos, del más reciente al más antiguo, con caducidad y revisión."""
    _profe_o_404(conn, profe_id)
    return documentos.de_la_profe(conn, profe_id)


@router.post("", status_code=201)
async def subir_documento(
    conn: Conn,
    profe_id: UUID,
    fichero: Annotated[UploadFile, File()],
    tipo_documento_id: Annotated[int, Form()],
    paso_id: Annotated[int | None, Form()] = None,
    fecha_emision: Annotated[date | None, Form()] = None,
) -> dict:
    """Sube un documento en nombre de la profe (PDF, imagen o Word, máx. 10 MB)."""
    profe = _profe_o_404(conn, profe_id)
    return await documentos.subir(
        conn, profe, fichero, tipo_documento_id, paso_id, fecha_emision, subido_por_profe=False
    )


@router.get("/{doc_id}/fichero")
def descargar_documento(conn: Conn, profe_id: UUID, doc_id: UUID) -> Response:
    return documentos.descarga(documentos.documento_o_404(conn, profe_id, doc_id))


@router.patch("/{doc_id}")
def revisar_documento(
    conn: Conn, usuario: UsuarioActual, profe_id: UUID, doc_id: UUID, datos: Revision
) -> dict:
    """Revisión: estado (aprobado, rechazado…) y comentario. También se puede corregir
    la fecha de emisión o el paso al que corresponde. Quien cambia el estado o el
    comentario queda como revisora (sale de la sesión)."""
    profe = _profe_o_404(conn, profe_id)
    documentos.documento_o_404(conn, profe_id, doc_id)
    cambios = datos.model_dump(exclude_unset=True)
    if {"estado", "comentario_revision"} & cambios.keys():
        cambios["revisado_por"] = usuario.id
    documentos.paso_de_su_programa(conn, cambios.get("paso_id"), profe["programa_id"])
    actualizar(conn, "documento", {"id": doc_id}, cambios)
    return documentos.uno(conn, doc_id)


@router.delete("/{doc_id}", status_code=204)
def borrar_documento(conn: Conn, profe_id: UUID, doc_id: UUID) -> Response:
    """Borra la fila y el fichero. Solo desde la gestión: la profe no borra los suyos,
    se lo pide a su orientadora."""
    doc = documentos.documento_o_404(conn, profe_id, doc_id)
    conn.execute("DELETE FROM documento WHERE id = %s", (doc_id,))
    almacenamiento.borrar(doc["gcs_uri"])
    return Response(status_code=204)
