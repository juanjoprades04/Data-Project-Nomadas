"""Vista de la profesora: sus recursos (vídeos, documentos, enlaces) con la nota que le
dejó el equipo. Solo los ve: asignarlos o quitarlos es cosa del equipo."""

from fastapi import APIRouter

from app.db import Conn
from app.permisos import DeLaProfe
from app.recursos_de_profe import de_la_profe

router = APIRouter(prefix="/mi", tags=["vista de la profesora"])


@router.get("/recursos")
def mis_recursos(conn: Conn, yo: DeLaProfe) -> list[dict]:
    """Los de su paso actual y los que le han asignado, con su nota y quién se lo asignó."""
    return de_la_profe(conn, yo.id)
