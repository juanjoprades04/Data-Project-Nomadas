"""Sesiones: quién hace cada petición.

Al entrar se crea una sesión y su código va en una cookie que el JavaScript del
navegador no puede leer (HttpOnly). En la base de datos solo queda el resumen del
código. Borrar la fila cierra la sesión al momento.

Las dependencias de FastAPI de este módulo dicen quién es el usuario; los permisos
por rol se añaden al proteger los routers.
"""

import os
from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import Cookie, Depends, HTTPException, Response

from app.db import Conn
from app.seguridad import nuevo_codigo, resumen

COOKIE = "pn_sesion"
DIAS_SESION = 7
# La última actividad se apunta como mucho cada 5 minutos: no hace falta escribir
# en la base de datos en cada petición para saber si alguien sigue entrando.
MINUTOS_ACTIVIDAD = 5


@dataclass(frozen=True)
class Usuario:
    acceso_id: UUID
    tipo: Literal["equipo", "profe"]
    id: UUID  # id del miembro del equipo o de la profe
    nombre: str | None
    email: str | None
    rol: Literal["admin", "orientadora", "profe"]

    def publico(self) -> dict:
        return {
            "tipo": self.tipo,
            "id": self.id,
            "nombre": self.nombre,
            "email": self.email,
            "rol": self.rol,
        }


def abrir(conn: psycopg.Connection, acceso_id: UUID, response: Response) -> "Usuario":
    """Crea la sesión, apunta el login y deja la cookie en la respuesta."""
    codigo = nuevo_codigo()
    conn.execute(
        "DELETE FROM privado.sesion WHERE acceso_id = %s AND caduca_en <= now()", (acceso_id,)
    )
    conn.execute(
        "INSERT INTO privado.sesion (codigo_hash, acceso_id, caduca_en) "
        "VALUES (%s, %s, now() + make_interval(days => %s))",
        (resumen(codigo), acceso_id, DIAS_SESION),
    )
    conn.execute(
        "UPDATE privado.acceso SET ultimo_login = now(), ultima_actividad = now() WHERE id = %s",
        (acceso_id,),
    )
    response.set_cookie(
        COOKIE,
        codigo,
        max_age=DIAS_SESION * 24 * 3600,
        path="/",
        httponly=True,  # el JavaScript no la ve: un script inyectado no puede robarla
        samesite="lax",  # otra web no puede usarla para hacer cambios en nuestro nombre
        secure=os.environ.get("COOKIE_SEGURA", "false") == "true",  # true con HTTPS
    )
    return _usuario(conn.execute(_SQL_USUARIO + "AND a.id = %s", (acceso_id,)).fetchone())


def cerrar(conn: psycopg.Connection, codigo: str | None, response: Response) -> None:
    if codigo:
        conn.execute("DELETE FROM privado.sesion WHERE codigo_hash = %s", (resumen(codigo),))
    response.delete_cookie(COOKIE, path="/")


_SQL_USUARIO = """
    SELECT a.id AS acceso_id,
           m.id AS miembro_id, m.nombre AS miembro_nombre, m.email AS miembro_email, m.rol,
           a.profe_id, d.nombre AS profe_nombre, d.email AS profe_email
    FROM privado.acceso a
    LEFT JOIN miembro_equipo m ON m.id = a.miembro_id
    LEFT JOIN privado.profe_datos_personales d ON d.profe_id = a.profe_id
    WHERE (m.activo OR a.profe_id IS NOT NULL)  -- desactivada = ya no entra
"""
_POR_SESION = (
    "AND a.id = (SELECT acceso_id FROM privado.sesion WHERE codigo_hash = %s AND caduca_en > now())"
)


def _usuario(fila: dict) -> Usuario:
    if fila["miembro_id"]:
        return Usuario(
            fila["acceso_id"], "equipo", fila["miembro_id"],
            fila["miembro_nombre"], fila["miembro_email"], fila["rol"],
        )  # fmt: skip
    return Usuario(
        fila["acceso_id"], "profe", fila["profe_id"],
        fila["profe_nombre"], fila["profe_email"], "profe",
    )  # fmt: skip


def usuario_opcional(
    conn: Conn, pn_sesion: Annotated[str | None, Cookie()] = None
) -> Usuario | None:
    """Quién hace la petición, o None si no hay sesión válida."""
    if not pn_sesion:
        return None
    fila = conn.execute(_SQL_USUARIO + _POR_SESION, (resumen(pn_sesion),)).fetchone()
    if fila is None:
        return None
    conn.execute(
        "UPDATE privado.acceso SET ultima_actividad = now() WHERE id = %s "
        "AND (ultima_actividad IS NULL "
        "     OR ultima_actividad < now() - make_interval(mins => %s))",
        (fila["acceso_id"], MINUTOS_ACTIVIDAD),
    )
    return _usuario(fila)


def usuario_actual(usuario: Annotated[Usuario | None, Depends(usuario_opcional)]) -> Usuario:
    """Como usuario_opcional, pero sin sesión responde 401."""
    if usuario is None:
        raise HTTPException(401, "No has iniciado sesión o tu sesión ha caducado")
    return usuario


UsuarioActual = Annotated[Usuario, Depends(usuario_actual)]
