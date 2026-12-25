"""Quién puede hacer qué. Se aplica por router en main.py y, en casos sueltos, por endpoint.

- Sin sesión: solo login, activar, logout y /health (401 en el resto).
- Profe: nada de la gestión (403). Tendrá sus propias rutas.
- Orientadora: ve todo y gestiona a las profes (ficha, eventos, documentos, recursos
  asignados, datos personales, invitaciones).
- Administradora: además, cambia la configuración (países, programas, pasos,
  documentos, recursos), el equipo y recalcula los ritmos.
"""

from typing import Annotated

from fastapi import Depends, HTTPException, Request

from app.sesion import Usuario, UsuarioActual

_LECTURA = {"GET", "HEAD", "OPTIONS"}


def solo_equipo(usuario: UsuarioActual) -> Usuario:
    if usuario.tipo != "equipo":
        raise HTTPException(403, "Esta parte es solo para el equipo")
    return usuario


DelEquipo = Annotated[Usuario, Depends(solo_equipo)]


def solo_admin(usuario: DelEquipo) -> Usuario:
    if usuario.rol != "admin":
        raise HTTPException(403, "Solo una administradora puede hacer esto")
    return usuario


def admin_para_cambiar(request: Request, usuario: DelEquipo) -> Usuario:
    """El equipo lo ve todo; cambiarlo (POST, PUT, PATCH, DELETE) solo una administradora."""
    if request.method not in _LECTURA and usuario.rol != "admin":
        raise HTTPException(403, "Solo una administradora puede cambiar esto")
    return usuario


EQUIPO = [Depends(solo_equipo)]
CONFIGURACION = [Depends(admin_para_cambiar)]
SOLO_ADMIN = [Depends(solo_admin)]
