"""Vista de la profesora: sus documentos. Los ve con su revisión y caducidad, sube
los nuevos y descarga los suyos. Mismos límites que en la gestión (app/documentos.py).

- Una profe finalizada ya no sube documentos: su proceso ha terminado.
- Ninguna borra ni revisa: borrar se lo pide a su orientadora, que lo hace desde la
  gestión (así el equipo no pierde algo que estaba revisando). Si se equivoca, sube
  otro y el equipo rechaza el malo.
- Pedir un documento de otra profe da 404, igual que si no existiera.
"""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile

from app import documentos
from app.db import Conn
from app.permisos import DeLaProfe

router = APIRouter(prefix="/mi/documentos", tags=["vista de la profesora"])


@router.get("")
def mis_documentos(conn: Conn, yo: DeLaProfe) -> list[dict]:
    """Del más reciente al más antiguo: estado (subido, en revisión, aprobado,
    rechazado), comentario de la revisión y cuándo caduca."""
    return documentos.de_la_profe(conn, yo.id)


@router.post("", status_code=201)
async def subir_mi_documento(
    conn: Conn,
    yo: DeLaProfe,
    fichero: Annotated[UploadFile, File()],
    tipo_documento_id: Annotated[int, Form()],
    paso_id: Annotated[int | None, Form()] = None,
    fecha_emision: Annotated[date | None, Form()] = None,
) -> dict:
    """PDF, imagen o Word, máx. 10 MB. Queda como subido por ella, pendiente de revisar."""
    profe = conn.execute(
        "SELECT id, programa_id, estado FROM profe WHERE id = %s", (yo.id,)
    ).fetchone()
    if profe["estado"] == "finalizada":
        raise HTTPException(
            403, "Tu proceso ha terminado: ya no hace falta subir documentos. "
            "Si necesitas algo, habla con tu orientadora."
        )  # fmt: skip
    return await documentos.subir(
        conn, profe, fichero, tipo_documento_id, paso_id, fecha_emision, subido_por_profe=True
    )


@router.get("/{doc_id}/fichero")
def descargar_mi_documento(conn: Conn, yo: DeLaProfe, doc_id: UUID) -> Response:
    return documentos.descarga(documentos.documento_o_404(conn, yo.id, doc_id))
