"""Documentos de la profe (CV, guías docentes, título…): subir, listar, descargar,
revisar y borrar. El fichero va a Cloud Storage (almacenamiento.py); aquí, sus datos.

La descarga pasa por la API: el navegador nunca habla con el bucket, así que quien
pueda ver el documento lo decidirá la API (con el login, solo las administradoras).
"""

import re
from datetime import date
from pathlib import PurePath
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field

from app import almacenamiento
from app.crud import actualizar
from app.db import Conn
from app.sesion import UsuarioActual

router = APIRouter(prefix="/profes/{profe_id}/documentos", tags=["documentos de la profe"])

TAMANO_MAXIMO = 10 * 1024 * 1024  # 10 MB
# Tipos admitidos: el tipo MIME que dice el navegador y la extensión deben cuadrar.
FORMATOS = {
    "application/pdf": {".pdf"},
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "application/msword": {".doc"},
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {".docx"},
}
EstadoDocumento = Literal["subido", "en_revision", "aprobado", "rechazado"]


class Revision(BaseModel):
    estado: EstadoDocumento | None = None
    comentario_revision: str | None = Field(default=None, max_length=1000)
    fecha_emision: date | None = None
    paso_id: int | None = None


_SELECT = """
    SELECT d.id, d.tipo_documento_id, t.nombre AS tipo, d.paso_id, p.nombre AS paso,
           d.nombre_archivo, d.mime_type, d.tamano_bytes, d.estado, d.fecha_emision,
           d.fecha_emision + t.caduca_en_dias AS caduca_el,
           coalesce(d.fecha_emision + t.caduca_en_dias < CURRENT_DATE, false) AS caducado,
           d.comentario_revision, m.nombre AS revisado_por, d.subido_por_profe, d.created_at
    FROM documento d
    JOIN tipo_documento t ON t.id = d.tipo_documento_id
    LEFT JOIN paso p ON p.id = d.paso_id
    LEFT JOIN miembro_equipo m ON m.id = d.revisado_por
"""


def _profe_o_404(conn: psycopg.Connection, profe_id: UUID) -> dict:
    fila = conn.execute("SELECT programa_id FROM profe WHERE id = %s", (profe_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Profe no encontrada")
    return fila


def _documento_o_404(conn: psycopg.Connection, profe_id: UUID, doc_id: UUID) -> dict:
    fila = conn.execute(
        "SELECT * FROM documento WHERE id = %s AND profe_id = %s", (doc_id, profe_id)
    ).fetchone()
    if fila is None:
        raise HTTPException(404, "Documento no encontrado")
    return fila


def _paso_de_su_programa(conn: psycopg.Connection, paso_id: int | None, programa_id: int):
    if paso_id is None:
        return
    paso = conn.execute("SELECT programa_id FROM paso WHERE id = %s", (paso_id,)).fetchone()
    if paso is None or paso["programa_id"] != programa_id:
        raise HTTPException(422, "Ese paso no es del programa de la profe")


def _nombre_seguro(nombre: str) -> str:
    """'../Mi CV (final).PDF' -> 'Mi_CV_final_.PDF': sin rutas ni caracteres raros."""
    base = PurePath(nombre.replace("\\", "/")).name
    return re.sub(r"[^\w.-]+", "_", base).strip("._") or "documento"


def _validar_fichero(fichero: UploadFile, contenido: bytes) -> str:
    mime = fichero.content_type or ""
    extension = PurePath(fichero.filename or "").suffix.lower()
    if extension not in FORMATOS.get(mime, set()):
        raise HTTPException(422, "Formato no admitido: solo PDF, JPG, PNG o Word (.doc, .docx)")
    if not contenido:
        raise HTTPException(422, "El fichero está vacío")
    if len(contenido) > TAMANO_MAXIMO:
        raise HTTPException(413, "El fichero supera los 10 MB")
    return mime


@router.get("")
def listar_documentos(conn: Conn, profe_id: UUID) -> list[dict]:
    """Sus documentos, del más reciente al más antiguo, con caducidad y revisión."""
    _profe_o_404(conn, profe_id)
    return conn.execute(
        _SELECT + "WHERE d.profe_id = %s ORDER BY d.created_at DESC", (profe_id,)
    ).fetchall()


@router.post("", status_code=201)
async def subir_documento(
    conn: Conn,
    profe_id: UUID,
    fichero: Annotated[UploadFile, File()],
    tipo_documento_id: Annotated[int, Form()],
    paso_id: Annotated[int | None, Form()] = None,
    fecha_emision: Annotated[date | None, Form()] = None,
) -> dict:
    profe = _profe_o_404(conn, profe_id)
    _paso_de_su_programa(conn, paso_id, profe["programa_id"])
    contenido = await fichero.read()
    mime = _validar_fichero(fichero, contenido)

    doc_id = uuid4()
    nombre = _nombre_seguro(fichero.filename or "")
    uri = almacenamiento.subir(f"profes/{profe_id}/{doc_id}/{nombre}", contenido, mime)
    try:
        conn.execute(
            """
            INSERT INTO documento (id, profe_id, tipo_documento_id, paso_id, gcs_uri,
                                   nombre_archivo, mime_type, tamano_bytes, fecha_emision,
                                   subido_por_profe)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, false)
            """,
            (
                doc_id,
                profe_id,
                tipo_documento_id,
                paso_id,
                uri,
                nombre,
                mime,
                len(contenido),
                fecha_emision,
            ),
        )
    except Exception:
        almacenamiento.borrar(uri)  # sin fila en la base, el fichero sobra
        raise
    return conn.execute(_SELECT + "WHERE d.id = %s", (doc_id,)).fetchone()


@router.get("/{doc_id}/fichero")
def descargar_documento(conn: Conn, profe_id: UUID, doc_id: UUID) -> Response:
    doc = _documento_o_404(conn, profe_id, doc_id)
    return Response(
        content=almacenamiento.descargar(doc["gcs_uri"]),
        media_type=doc["mime_type"],
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(doc['nombre_archivo'])}"
        },
    )


@router.patch("/{doc_id}")
def revisar_documento(
    conn: Conn, usuario: UsuarioActual, profe_id: UUID, doc_id: UUID, datos: Revision
) -> dict:
    """Revisión: estado (aprobado, rechazado…) y comentario. También se puede corregir
    la fecha de emisión o el paso al que corresponde. Quien cambia el estado o el
    comentario queda como revisora (sale de la sesión)."""
    profe = _profe_o_404(conn, profe_id)
    _documento_o_404(conn, profe_id, doc_id)
    cambios = datos.model_dump(exclude_unset=True)
    if {"estado", "comentario_revision"} & cambios.keys():
        cambios["revisado_por"] = usuario.id
    _paso_de_su_programa(conn, cambios.get("paso_id"), profe["programa_id"])
    actualizar(conn, "documento", {"id": doc_id}, cambios)
    return conn.execute(_SELECT + "WHERE d.id = %s", (doc_id,)).fetchone()


@router.delete("/{doc_id}", status_code=204)
def borrar_documento(conn: Conn, profe_id: UUID, doc_id: UUID) -> Response:
    """Borra la fila y el fichero."""
    doc = _documento_o_404(conn, profe_id, doc_id)
    conn.execute("DELETE FROM documento WHERE id = %s", (doc_id,))
    almacenamiento.borrar(doc["gcs_uri"])
    return Response(status_code=204)
