"""Equipo: administradoras y orientadoras.

Una administradora da de alta a otra persona con su email; con ese email entrará
(el login va en su propia rama). No se borra a nadie: se desactiva, porque su nombre
debe seguir en los eventos, revisiones y asignaciones que registró. Siempre tiene que
quedar al menos una administradora activa, o nadie podría gestionar nada.
"""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.crud import actualizar
from app.cuentas import cerrar_sesiones
from app.db import Conn

router = APIRouter(prefix="/equipo", tags=["equipo"])

Rol = Literal["admin", "orientadora"]
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
# Con su acceso: sin_invitar, invitada, invitacion_caducada o activa, y cuándo entró
# por última vez (la contraseña nunca sale de privado).
_SELECT = """
    SELECT m.id, m.nombre, m.email, m.rol, m.activo,
           coalesce(a.estado, 'sin_invitar') AS estado_acceso, a.ultimo_login, a.ultima_actividad
    FROM miembro_equipo m LEFT JOIN privado.v_acceso a ON a.miembro_id = m.id
"""


class MiembroNuevo(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    email: str = Field(pattern=EMAIL, max_length=320)
    rol: Rol = "orientadora"

    @field_validator("email")
    @classmethod
    def a_minusculas(cls, v: str) -> str:
        return v.lower()


class MiembroCambios(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=200)
    email: str | None = Field(default=None, pattern=EMAIL, max_length=320)
    rol: Rol | None = None
    activo: bool | None = None

    @field_validator("email")
    @classmethod
    def a_minusculas(cls, v: str | None) -> str | None:
        return v.lower() if v else v


@router.get("")
def listar_equipo(conn: Conn, activo: bool | None = None) -> list[dict]:
    return conn.execute(
        _SELECT + "WHERE %(activo)s::bool IS NULL OR m.activo = %(activo)s "
        "ORDER BY m.activo DESC, m.nombre",
        {"activo": activo},
    ).fetchall()


@router.post("", status_code=201)
def crear_miembro(conn: Conn, datos: MiembroNuevo) -> dict:
    nuevo = conn.execute(
        "INSERT INTO miembro_equipo (nombre, email, rol) VALUES (%s, %s, %s) RETURNING id",
        (datos.nombre, datos.email, datos.rol),
    ).fetchone()
    return _ver(conn, nuevo["id"])


@router.patch("/{miembro_id}")
def editar_miembro(conn: Conn, miembro_id: UUID, datos: MiembroCambios) -> dict:
    cambios = datos.model_dump(exclude_unset=True)
    deja_de_ser_admin = cambios.get("activo") is False or cambios.get("rol") == "orientadora"
    if deja_de_ser_admin:
        _no_dejar_sin_administradoras(conn, miembro_id)
    if actualizar(conn, "miembro_equipo", {"id": miembro_id}, cambios) is None:
        raise HTTPException(404, "Miembro del equipo no encontrado")
    if cambios.get("activo") is False:
        cerrar_sesiones(conn, miembro_id=miembro_id)
    return _ver(conn, miembro_id)


def _ver(conn: Conn, miembro_id: UUID) -> dict:
    return conn.execute(_SELECT + "WHERE m.id = %s", (miembro_id,)).fetchone()


def _no_dejar_sin_administradoras(conn: Conn, miembro_id: UUID) -> None:
    # Se bloquean las filas de admins activas para que dos cambios a la vez no las
    # dejen a cero entre los dos.
    admins = conn.execute(
        "SELECT id FROM miembro_equipo WHERE rol = 'admin' AND activo FOR UPDATE"
    ).fetchall()
    if [a["id"] for a in admins] == [miembro_id]:
        raise HTTPException(
            422, "Es la única administradora activa: antes hay que dar de alta otra"
        )
