"""Vista de la profesora: sus datos personales. Ve su nombre y su email y corrige su
teléfono. El nombre y el email los cambia el equipo: el email es con lo que entra, y
cambiarlo por error la dejaría fuera.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from app.crud import actualizar
from app.db import Conn
from app.permisos import DeLaProfe
from app.routers.datos_personales import TABLA, Telefono

router = APIRouter(prefix="/mi/datos", tags=["vista de la profesora"])


class MisCambios(BaseModel):
    # Cualquier otro campo (nombre, email) da 422 en vez de ignorarse en silencio.
    model_config = ConfigDict(extra="forbid")

    telefono: Telefono | None = None  # null = quitarlo


def _publico(fila: dict) -> dict:
    return {"nombre": fila["nombre"], "email": fila["email"], "telefono": fila["telefono"]}


@router.get("")
def mis_datos(conn: Conn, yo: DeLaProfe) -> dict:
    fila = conn.execute(f"SELECT * FROM {TABLA} WHERE profe_id = %s", (yo.id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "No tienes datos personales guardados")
    return _publico(fila)


@router.patch("")
def corregir_mis_datos(conn: Conn, yo: DeLaProfe, datos: MisCambios) -> dict:
    """Solo el teléfono, p. ej. {"telefono": "+353 87 123 4567"}."""
    fila = actualizar(conn, TABLA, {"profe_id": yo.id}, datos.model_dump(exclude_unset=True))
    if fila is None:
        raise HTTPException(404, "No tienes datos personales guardados")
    return _publico(fila)
