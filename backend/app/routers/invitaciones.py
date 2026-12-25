"""Invitaciones: el enlace con el que alguien elige su contraseña y entra por primera vez.

No se mandan emails: la administradora copia el enlace y se lo hace llegar a la
persona. El enlace sirve una vez y caduca a los 7 días. Volver a invitar invalida el
anterior; también sirve si alguien ha olvidado su contraseña.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException

from app.cuentas import invitar
from app.db import Conn
from app.permisos import SOLO_ADMIN

router = APIRouter(tags=["invitaciones"])


# Dar acceso a alguien del equipo es cosa de una administradora; a una profe, de cualquiera.
@router.post("/equipo/{miembro_id}/invitacion", status_code=201, dependencies=SOLO_ADMIN)
def invitar_miembro(conn: Conn, miembro_id: UUID) -> dict:
    miembro = conn.execute(
        "SELECT activo FROM miembro_equipo WHERE id = %s", (miembro_id,)
    ).fetchone()
    if miembro is None:
        raise HTTPException(404, "Miembro del equipo no encontrado")
    if not miembro["activo"]:
        raise HTTPException(422, "Está desactivada: actívala antes de invitarla")
    return invitar(conn, miembro_id=miembro_id)


@router.post("/profes/{profe_id}/invitacion", status_code=201)
def invitar_profe(conn: Conn, profe_id: UUID) -> dict:
    profe = conn.execute(
        "SELECT p.estado, d.email FROM profe p "
        "LEFT JOIN privado.profe_datos_personales d ON d.profe_id = p.id WHERE p.id = %s",
        (profe_id,),
    ).fetchone()
    if profe is None:
        raise HTTPException(404, "Profe no encontrada")
    if profe["estado"] == "abandono":
        raise HTTPException(422, "Ha abandonado el programa: cambia su estado antes de invitarla")
    if profe["email"] is None:
        # Entra con su email: sin él no podría hacer login después de activar.
        raise HTTPException(422, "La profe no tiene email: añádelo en sus datos personales")
    return invitar(conn, profe_id=profe_id)
