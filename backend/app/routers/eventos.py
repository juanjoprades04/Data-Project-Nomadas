"""Eventos de la profe: cada cambio de estado de un paso es una fila nueva.

Regla R1 de la base de datos: los eventos nunca se editan ni se borran. Si algo se
apuntó mal, se corrige con un evento nuevo (POST .../correccion) que deja escrito qué
corrige y por qué; el estado del paso pasa a ser el del último evento.
"""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import AfterValidator, BaseModel, Field

from app.db import Conn
from app.sesion import UsuarioActual

router = APIRouter(prefix="/profes/{profe_id}/eventos", tags=["eventos de la profe"])

EstadoPaso = Literal["pendiente", "en_curso", "hecho", "no_aplica"]


def _no_futura(v: date | None) -> date | None:
    if v and v > date.today():
        raise ValueError("La fecha real no puede ser futura")
    return v


FechaReal = Annotated[date | None, AfterValidator(_no_futura)]


class EventoNuevo(BaseModel):
    paso_id: int
    estado: EstadoPaso
    fecha_real: FechaReal = Field(default=None, description="Si se marca 'hecho' sin fecha, hoy")
    fecha_aproximada: bool = Field(default=False, description="La fecha es una estimación")
    nota: str | None = Field(default=None, max_length=500)


class Correccion(BaseModel):
    estado: EstadoPaso = Field(description="El estado correcto del paso")
    fecha_real: FechaReal = None
    fecha_aproximada: bool = False
    motivo: str = Field(min_length=3, max_length=400, description="Por qué se corrige")


def _profe_o_404(conn: psycopg.Connection, profe_id: UUID) -> dict:
    fila = conn.execute("SELECT programa_id FROM profe WHERE id = %s", (profe_id,)).fetchone()
    if fila is None:
        raise HTTPException(404, "Profe no encontrada")
    return fila


def _insertar(
    conn: psycopg.Connection,
    profe_id: UUID,
    paso_id: int,
    datos: EventoNuevo | Correccion,
    nota: str | None,
    registrado_por: UUID,
) -> dict:
    fecha = datos.fecha_real
    if datos.estado == "hecho" and fecha is None:
        fecha = date.today()
    return conn.execute(
        """
        INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, fecha_aproximada,
                                 origen, registrado_por, nota)
        VALUES (%s, %s, %s, %s, %s, 'equipo', %s, %s)
        RETURNING *
        """,
        (
            profe_id,
            paso_id,
            datos.estado,
            fecha,
            datos.fecha_aproximada,
            registrado_por,
            nota,
        ),
    ).fetchone()


@router.get("")
def historial(conn: Conn, profe_id: UUID) -> list[dict]:
    """Todos los eventos, del más reciente al más antiguo, con quién los registró."""
    _profe_o_404(conn, profe_id)
    return conn.execute(
        """
        SELECT e.id, e.paso_id, p.nombre AS paso, e.estado, e.fecha_real, e.fecha_aproximada,
               e.fecha_registro, e.origen, e.nota, m.nombre AS registrado_por
        FROM evento_paso e
        JOIN paso p ON p.id = e.paso_id
        LEFT JOIN miembro_equipo m ON m.id = e.registrado_por
        WHERE e.profe_id = %s
        ORDER BY e.fecha_registro DESC, e.id DESC
        """,
        (profe_id,),
    ).fetchall()


@router.post("", status_code=201)
def registrar_evento(
    conn: Conn, usuario: UsuarioActual, profe_id: UUID, datos: EventoNuevo
) -> dict:
    """Apunta un cambio de estado de un paso de su programa. Quién lo registra sale de
    la sesión: no se puede apuntar en nombre de otra persona."""
    profe = _profe_o_404(conn, profe_id)
    paso = conn.execute("SELECT programa_id FROM paso WHERE id = %s", (datos.paso_id,)).fetchone()
    if paso is None or paso["programa_id"] != profe["programa_id"]:
        raise HTTPException(422, "Ese paso no es del programa de la profe")
    return _insertar(conn, profe_id, datos.paso_id, datos, datos.nota, usuario.id)


@router.post("/{evento_id}/correccion", status_code=201)
def corregir_evento(
    conn: Conn, usuario: UsuarioActual, profe_id: UUID, evento_id: int, datos: Correccion
) -> dict:
    """Corrige un evento mal apuntado con otro nuevo del mismo paso. El original se queda
    en el historial: así se sabe qué pasó, qué se corrigió y por qué."""
    _profe_o_404(conn, profe_id)
    original = conn.execute(
        "SELECT paso_id FROM evento_paso WHERE id = %s AND profe_id = %s", (evento_id, profe_id)
    ).fetchone()
    if original is None:
        raise HTTPException(404, "Ese evento no es de esta profe")
    nota = f"Corrige el evento #{evento_id}: {datos.motivo}"
    return _insertar(conn, profe_id, original["paso_id"], datos, nota, usuario.id)


@router.api_route("/{evento_id}", methods=["PUT", "PATCH", "DELETE"], status_code=405)
def evento_inmutable(profe_id: UUID, evento_id: int) -> None:
    """No permitido (regla R1): un evento no se edita ni se borra."""
    raise HTTPException(
        405,
        "Los eventos no se editan ni se borran: para corregirlo, "
        f"POST /profes/{profe_id}/eventos/{evento_id}/correccion",
    )
