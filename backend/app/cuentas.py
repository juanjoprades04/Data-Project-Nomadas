"""Cuentas de acceso (esquema privado): invitar a alguien para que elija su contraseña.

La cuenta se crea al invitar por primera vez. Invitar de nuevo invalida el enlace
anterior sin usar; también sirve cuando alguien ha olvidado su contraseña: con el
enlace nuevo elige otra.
"""

from datetime import datetime
from uuid import UUID

import psycopg

from app.seguridad import nuevo_codigo, resumen

DIAS_INVITACION = 7
RUTA_ACTIVAR = "/#/activar?codigo="

_SQL_CUENTA = {
    "miembro_id": (
        "INSERT INTO privado.acceso (miembro_id) VALUES (%s) "
        "ON CONFLICT (miembro_id) DO UPDATE SET miembro_id = EXCLUDED.miembro_id RETURNING id"
    ),
    "profe_id": (
        "INSERT INTO privado.acceso (profe_id) VALUES (%s) "
        "ON CONFLICT (profe_id) DO UPDATE SET profe_id = EXCLUDED.profe_id RETURNING id"
    ),
}


def invitar(
    conn: psycopg.Connection, *, miembro_id: UUID | None = None, profe_id: UUID | None = None
) -> dict:
    """Crea (o renueva) el enlace de activación. Devuelve {enlace, caduca_en}.

    El enlace es una ruta del front; el código solo se ve aquí: en la base de datos
    queda su resumen.
    """
    columna, valor = ("miembro_id", miembro_id) if miembro_id else ("profe_id", profe_id)
    acceso_id = conn.execute(_SQL_CUENTA[columna], (valor,)).fetchone()["id"]
    conn.execute(
        "DELETE FROM privado.invitacion WHERE acceso_id = %s AND usada_en IS NULL", (acceso_id,)
    )
    codigo = nuevo_codigo()
    caduca_en: datetime = conn.execute(
        "INSERT INTO privado.invitacion (codigo_hash, acceso_id, caduca_en) "
        "VALUES (%s, %s, now() + make_interval(days => %s)) RETURNING caduca_en",
        (resumen(codigo), acceso_id, DIAS_INVITACION),
    ).fetchone()["caduca_en"]
    return {"enlace": RUTA_ACTIVAR + codigo, "caduca_en": caduca_en}
