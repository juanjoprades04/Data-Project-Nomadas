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

# Quién puede entrar: alguien del equipo que siga activo o una profe que no haya
# abandonado (una profe finalizada sí entra, para consultar su recorrido y sus
# documentos). Una sola regla para el login, la sesión y la activación. Las consultas
# que la usan llaman "a" a privado.acceso y añaden TITULAR para unir a su dueña.
TITULAR = """
    LEFT JOIN miembro_equipo m ON m.id = a.miembro_id
    LEFT JOIN profe p ON p.id = a.profe_id
"""
PUEDE_ENTRAR = "(m.activo OR p.estado <> 'abandono')"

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


def activar(conn: psycopg.Connection, codigo: str, password_hash: str) -> UUID | None:
    """Guarda la contraseña con un enlace válido y lo gasta. Devuelve la cuenta o None.

    Las sesiones que hubiera se cierran: si alguien cambia de contraseña porque la
    había perdido o se la habían robado, nadie sigue dentro con la antigua.
    """
    fila = conn.execute(
        f"""
        SELECT i.acceso_id FROM privado.invitacion i
        JOIN privado.acceso a ON a.id = i.acceso_id
        {TITULAR}
        WHERE i.codigo_hash = %s AND i.usada_en IS NULL AND i.caduca_en > now()
          AND {PUEDE_ENTRAR}
        FOR UPDATE OF i
        """,
        (resumen(codigo),),
    ).fetchone()
    if fila is None:
        return None
    acceso_id = fila["acceso_id"]
    conn.execute(
        "UPDATE privado.invitacion SET usada_en = now() WHERE codigo_hash = %s",
        (resumen(codigo),),
    )
    conn.execute(
        "UPDATE privado.acceso SET password_hash = %s, activado_en = now() WHERE id = %s",
        (password_hash, acceso_id),
    )
    conn.execute("DELETE FROM privado.sesion WHERE acceso_id = %s", (acceso_id,))
    return acceso_id


def cerrar_sesiones(
    conn: psycopg.Connection, *, miembro_id: UUID | None = None, profe_id: UUID | None = None
) -> None:
    """Echa a alguien de todos sus dispositivos (al desactivarla o si abandona).

    Ya no podría entrar igualmente, pero así sus sesiones no vuelven a valer si se la
    reactiva: tendrá que entrar otra vez con su contraseña.
    """
    conn.execute(
        "DELETE FROM privado.sesion WHERE acceso_id IN "
        "(SELECT id FROM privado.acceso WHERE miembro_id = %s OR profe_id = %s)",
        (miembro_id, profe_id),
    )
