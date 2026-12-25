"""Login: activar la cuenta, entrar, salir y saber quién eres.

Sirve igual para el equipo y para las profes: cada uno entra con su email y la
contraseña que eligió al activar su cuenta con el enlace de invitación.
"""

from typing import Annotated

from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import AfterValidator, BaseModel, Field

from app import cuentas, sesion
from app.db import Conn
from app.seguridad import cifrar, comprobar
from app.sesion import UsuarioActual

router = APIRouter(prefix="/auth", tags=["login"])


def _normalizar(email: str) -> str:
    return email.strip().lower()


class Credenciales(BaseModel):
    email: Annotated[str, Field(max_length=320), AfterValidator(_normalizar)]
    password: str = Field(max_length=200)


class Activacion(BaseModel):
    codigo: str = Field(max_length=100)
    password: str = Field(min_length=10, max_length=200)


# Primero el equipo; una profe solo entra si tiene email en sus datos personales.
_SQL_CUENTA = """
    SELECT a.id, a.password_hash
    FROM privado.acceso a
    LEFT JOIN miembro_equipo m ON m.id = a.miembro_id
    LEFT JOIN privado.profe_datos_personales d ON d.profe_id = a.profe_id
    WHERE (m.email = %(email)s AND m.activo) OR d.email = %(email)s
    ORDER BY a.miembro_id IS NULL
    LIMIT 1
"""


@router.post("/activar")
def activar(conn: Conn, datos: Activacion, response: Response) -> dict:
    """Elige la contraseña con el código del enlace y entra. El enlace queda gastado.

    También sirve para cambiar de contraseña con un enlace nuevo: las sesiones
    abiertas con la anterior se cierran.
    """
    acceso_id = cuentas.activar(conn, datos.codigo, cifrar(datos.password))
    if acceso_id is None:
        raise HTTPException(422, "El enlace no es válido, ya se usó o ha caducado: pide uno nuevo")
    return sesion.abrir(conn, acceso_id, response).publico()


@router.post("/login")
def login(conn: Conn, datos: Credenciales, response: Response) -> dict:
    """Si el email y la contraseña son correctos, abre la sesión (cookie) y dice quién eres."""
    cuenta = conn.execute(_SQL_CUENTA, {"email": datos.email}).fetchone()
    # Mismo mensaje y mismo tiempo exista o no el email: no se delata quién tiene cuenta.
    if not comprobar(cuenta["password_hash"] if cuenta else None, datos.password):
        raise HTTPException(401, "Email o contraseña incorrectos")
    return sesion.abrir(conn, cuenta["id"], response).publico()


@router.post("/logout", status_code=204)
def logout(
    conn: Conn, response: Response, pn_sesion: Annotated[str | None, Cookie()] = None
) -> None:
    """Cierra la sesión. Sin sesión no falla: el resultado es el mismo."""
    sesion.cerrar(conn, pn_sesion, response)


@router.get("/yo")
def yo(usuario: UsuarioActual) -> dict:
    """Quién soy: lo usa el front para saber qué pantallas enseñar. 401 sin sesión."""
    return usuario.publico()
