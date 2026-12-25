"""Ayudas SQL que repiten todos los routers de gestión."""

from fastapi import HTTPException
from psycopg import Connection, sql


def actualizar(conn: Connection, tabla: str, clave: dict, cambios: dict) -> dict | None:
    """UPDATE parcial: solo las columnas de `cambios`. Devuelve la fila o None si no existe.

    Los nombres de tabla y columnas vienen siempre del código (modelos Pydantic), nunca
    del usuario; aun así se escapan con sql.Identifier.
    """
    if not cambios:
        raise HTTPException(422, "No hay nada que cambiar")
    consulta = sql.SQL("UPDATE {tabla} SET {set} WHERE {where} RETURNING *").format(
        tabla=sql.Identifier(*tabla.split(".")),
        set=sql.SQL(", ").join(
            sql.SQL("{} = {}").format(sql.Identifier(c), sql.Placeholder(f"v_{c}")) for c in cambios
        ),
        where=sql.SQL(" AND ").join(
            sql.SQL("{} = {}").format(sql.Identifier(c), sql.Placeholder(f"k_{c}")) for c in clave
        ),
    )
    valores = {f"v_{c}": v for c, v in cambios.items()} | {f"k_{c}": v for c, v in clave.items()}
    return conn.execute(consulta, valores).fetchone()


def borrar(conn: Connection, tabla: str, clave: dict) -> bool:
    """DELETE por clave. Devuelve False si no existía. Si está en uso, la base de datos
    lanza ForeignKeyViolation y errores.py lo convierte en 409."""
    consulta = sql.SQL("DELETE FROM {tabla} WHERE {where}").format(
        tabla=sql.Identifier(*tabla.split(".")),
        where=sql.SQL(" AND ").join(
            sql.SQL("{} = {}").format(sql.Identifier(c), sql.Placeholder(c)) for c in clave
        ),
    )
    return conn.execute(consulta, clave).rowcount > 0
