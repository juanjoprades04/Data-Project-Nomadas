"""Documentos de una profe (CV, guías docentes, título…): las reglas comunes.

Lo usan la gestión (/profes/{id}/documentos) y la vista de la profesora
(/mi/documentos), así los límites y lo que se enseña son siempre los mismos.
El fichero va a Cloud Storage (almacenamiento.py); en la base de datos, sus datos.
"""

import re
from datetime import date
from pathlib import PurePath
from urllib.parse import quote
from uuid import UUID, uuid4

import psycopg
from fastapi import HTTPException, Response, UploadFile

from app import almacenamiento

TAMANO_MAXIMO = 10 * 1024 * 1024  # 10 MB
# Tipos admitidos: el tipo MIME que dice el navegador y la extensión deben cuadrar.
FORMATOS = {
    "application/pdf": {".pdf"},
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "application/msword": {".doc"},
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {".docx"},
}

SELECT = """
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


def de_la_profe(conn: psycopg.Connection, profe_id: UUID) -> list[dict]:
    """Sus documentos, del más reciente al más antiguo, con caducidad y revisión."""
    return conn.execute(
        SELECT + "WHERE d.profe_id = %s ORDER BY d.created_at DESC", (profe_id,)
    ).fetchall()


def uno(conn: psycopg.Connection, doc_id: UUID) -> dict:
    return conn.execute(SELECT + "WHERE d.id = %s", (doc_id,)).fetchone()


def documento_o_404(conn: psycopg.Connection, profe_id: UUID, doc_id: UUID) -> dict:
    """El documento, solo si es de esa profe. Si es de otra, 404 igual que si no existe:
    así no se puede ni saber si existe."""
    fila = conn.execute(
        "SELECT * FROM documento WHERE id = %s AND profe_id = %s", (doc_id, profe_id)
    ).fetchone()
    if fila is None:
        raise HTTPException(404, "Documento no encontrado")
    return fila


def paso_de_su_programa(conn: psycopg.Connection, paso_id: int | None, programa_id: int):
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


async def subir(
    conn: psycopg.Connection,
    profe: dict,
    fichero: UploadFile,
    tipo_documento_id: int,
    paso_id: int | None,
    fecha_emision: date | None,
    subido_por_profe: bool,
) -> dict:
    """Valida, guarda el fichero en Cloud Storage y apunta el documento. `profe` lleva
    su id y su programa_id. Si la base de datos lo rechaza, borra el fichero."""
    paso_de_su_programa(conn, paso_id, profe["programa_id"])
    contenido = await fichero.read()
    mime = _validar_fichero(fichero, contenido)

    doc_id = uuid4()
    nombre = _nombre_seguro(fichero.filename or "")
    uri = almacenamiento.subir(f"profes/{profe['id']}/{doc_id}/{nombre}", contenido, mime)
    try:
        conn.execute(
            """
            INSERT INTO documento (id, profe_id, tipo_documento_id, paso_id, gcs_uri,
                                   nombre_archivo, mime_type, tamano_bytes, fecha_emision,
                                   subido_por_profe)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                doc_id,
                profe["id"],
                tipo_documento_id,
                paso_id,
                uri,
                nombre,
                mime,
                len(contenido),
                fecha_emision,
                subido_por_profe,
            ),
        )
    except Exception:
        almacenamiento.borrar(uri)  # sin fila en la base, el fichero sobra
        raise
    return uno(conn, doc_id)


def descarga(doc: dict) -> Response:
    """El fichero, como descarga con su nombre. Pasa siempre por la API: el navegador
    nunca habla con el bucket, así que quién puede verlo lo decide la API."""
    return Response(
        content=almacenamiento.descargar(doc["gcs_uri"]),
        media_type=doc["mime_type"],
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(doc['nombre_archivo'])}"
        },
    )
