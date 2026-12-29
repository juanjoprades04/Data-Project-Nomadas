"""Datos personales de la profe: nombre, email y teléfono (esquema `privado`, RGPD).

Viven aparte del seguimiento: la analítica solo usa el código de la profe. Borrarlos
es el derecho al olvido: desaparecen nombre, contacto y su cuenta para entrar, y su
historial queda con el seudónimo.

Desde la gestión los ve y cambia el equipo; la profe ve los suyos y corrige su
teléfono en /mi/datos (mi_datos.py).
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import AfterValidator, BaseModel, Field

from app.crud import actualizar, borrar
from app.db import Conn

router = APIRouter(prefix="/profes/{profe_id}/datos-personales", tags=["datos personales"])

TABLA = "privado.profe_datos_personales"
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
TELEFONO = r"^\+?[0-9 ()-]{6,20}$"  # '+353 87 123 4567', '600 123 456'

Nombre = Annotated[str, Field(min_length=1, max_length=200)]
Email = Annotated[str, Field(pattern=EMAIL, max_length=320), AfterValidator(str.lower)]
Telefono = Annotated[str, Field(pattern=TELEFONO)]


class DatosPersonales(BaseModel):
    nombre: Nombre
    email: Email | None = None
    telefono: Telefono | None = None


class DatosCambios(BaseModel):
    nombre: Nombre | None = None
    email: Email | None = None
    telefono: Telefono | None = None


def _profe_o_404(conn: Conn, profe_id: UUID) -> None:
    if conn.execute("SELECT 1 FROM profe WHERE id = %s", (profe_id,)).fetchone() is None:
        raise HTTPException(404, "Profe no encontrada")


def _publico(fila: dict) -> dict:
    return {"nombre": fila["nombre"], "email": fila["email"], "telefono": fila["telefono"]}


@router.get("")
def ver_datos(conn: Conn, profe_id: UUID) -> dict | None:
    """Sus datos, o null si no tiene (o si se borraron por el derecho al olvido)."""
    _profe_o_404(conn, profe_id)
    fila = conn.execute(f"SELECT * FROM {TABLA} WHERE profe_id = %s", (profe_id,)).fetchone()
    return _publico(fila) if fila else None


@router.put("")
def guardar_datos(conn: Conn, profe_id: UUID, datos: DatosPersonales) -> dict:
    """Crea o sustituye todos sus datos personales."""
    _profe_o_404(conn, profe_id)
    fila = conn.execute(
        f"""
        INSERT INTO {TABLA} (profe_id, nombre, email, telefono) VALUES (%s, %s, %s, %s)
        ON CONFLICT (profe_id) DO UPDATE
            SET nombre = EXCLUDED.nombre, email = EXCLUDED.email, telefono = EXCLUDED.telefono
        RETURNING *
        """,
        (profe_id, datos.nombre, datos.email, datos.telefono),
    ).fetchone()
    return _publico(fila)


@router.patch("")
def editar_datos(conn: Conn, profe_id: UUID, datos: DatosCambios) -> dict:
    """Cambia solo lo que se envía, p. ej. {"telefono": "+353 87 000 0000"}."""
    _profe_o_404(conn, profe_id)
    fila = actualizar(conn, TABLA, {"profe_id": profe_id}, datos.model_dump(exclude_unset=True))
    if fila is None:
        raise HTTPException(404, "La profe no tiene datos personales: créalos con PUT")
    return _publico(fila)


@router.delete("", status_code=204)
def olvidar_datos(conn: Conn, profe_id: UUID) -> Response:
    """Derecho al olvido: borra nombre, email y teléfono, y también su cuenta (el hash de
    su contraseña y cuándo entró). Así se cierran sus sesiones y caducan sus enlaces de
    invitación (en cascada). El seguimiento se queda, con su código como seudónimo."""
    _profe_o_404(conn, profe_id)
    if not borrar(conn, TABLA, {"profe_id": profe_id}):
        raise HTTPException(404, "La profe no tiene datos personales")
    conn.execute("DELETE FROM privado.acceso WHERE profe_id = %s", (profe_id,))
    return Response(status_code=204)
