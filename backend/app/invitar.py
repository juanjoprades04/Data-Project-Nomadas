"""Enlace de activación de una persona del equipo, desde la terminal.

Sirve para la primera administradora (todavía no hay nadie que pueda invitarla desde
la pantalla) o si la única administradora pierde su contraseña:

    docker compose exec api python -m app.invitar admin@example.com
"""

import os
import sys

import psycopg
from psycopg.rows import dict_row

from app.cuentas import invitar
from app.db import database_url


def enlace_para(conn: psycopg.Connection, email: str) -> str:
    """Texto con el enlace, o ValueError si el email no es de nadie activo del equipo."""
    miembro = conn.execute(
        "SELECT id, activo FROM miembro_equipo WHERE email = %s", (email.strip().lower(),)
    ).fetchone()
    if miembro is None:
        raise ValueError(f"{email} no es de nadie del equipo")
    if not miembro["activo"]:
        raise ValueError(f"{email} está desactivada")
    inv = invitar(conn, miembro_id=miembro["id"])
    url_front = os.environ.get("URL_FRONT", "http://localhost:3000").rstrip("/")
    return (
        f"Enlace de activación para {email} (caduca el {inv['caduca_en']:%d/%m/%Y %H:%M %Z}):\n"
        f"  {url_front}{inv['enlace']}"
    )


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Uso: python -m app.invitar <email>", file=sys.stderr)
        return 2
    with psycopg.connect(database_url(), row_factory=dict_row) as conn:
        try:
            print(enlace_para(conn, argv[1]))
        except ValueError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
