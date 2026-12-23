"""Profes: listado del panel, ficha, alta, estado y registro de pasos."""

from datetime import date
from typing import Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.crud import actualizar
from app.db import Conn

router = APIRouter(tags=["profes"])

EstadoProfe = Literal["activa", "pausada", "finalizada", "abandono"]
EstadoPaso = Literal["pendiente", "en_curso", "hecho", "no_aplica"]


class ProfeNueva(BaseModel):
    programa_id: int = Field(description="Id del programa (GET /programas)")
    fecha_alta: date | None = None
    codigo: str | None = Field(default=None, pattern=r"^P\d{4}$")


class ProfeCambios(BaseModel):
    """Cualquier campo de la profe. Solo se cambia lo que se envía."""

    codigo: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{1,20}$")
    programa_id: int | None = Field(default=None, description="Solo si aún no tiene eventos")
    fecha_alta: date | None = None
    estado: EstadoProfe | None = None
    vive_en_destino: bool | None = Field(default=None, description="Se salta la mudanza")
    orientadora_id: UUID | None = Field(default=None, description="null = sin orientadora")


class EventoNuevo(BaseModel):
    paso_id: int
    estado: EstadoPaso
    fecha_real: date | None = None
    nota: str | None = Field(default=None, max_length=500)


@router.get("/profes")
def listar_profes(
    conn: Conn,
    programa_id: int | None = None,
    pais: str | None = None,
    estado: EstadoProfe | None = None,
) -> list[dict]:
    """Listado del panel: cada profe con su paso actual, días en él y ritmo.
    Se puede filtrar por programa (id), país (código ISO) y estado."""
    return conn.execute(
        """
        SELECT pr.id, pr.codigo, pr.programa_id, g.codigo AS programa,
               g.nombre AS programa_nombre, g.pais, pr.estado, pr.fecha_alta,
               v.paso_id, v.paso, v.dias_en_paso, v.ritmo,
               (SELECT count(*) FROM v_estado_paso s
                 WHERE s.profe_id = pr.id AND s.estado IN ('hecho', 'no_aplica')) AS pasos_hechos,
               (SELECT count(*) FROM paso p WHERE p.programa_id = pr.programa_id) AS pasos_total
        FROM profe pr
        JOIN programa g ON g.id = pr.programa_id
        LEFT JOIN v_panel_equipo v ON v.profe_id = pr.id
        WHERE (%(programa_id)s::int IS NULL OR pr.programa_id = %(programa_id)s)
          AND (%(pais)s::text IS NULL OR g.pais = upper(%(pais)s))
          AND (%(estado)s::estado_profe IS NULL OR pr.estado = %(estado)s)
        ORDER BY pr.codigo
        """,
        {"programa_id": programa_id, "pais": pais, "estado": estado},
    ).fetchall()


def _profe_o_404(conn: psycopg.Connection, profe_id: UUID) -> dict:
    fila = conn.execute(
        """
        SELECT pr.id, pr.codigo, pr.estado, pr.fecha_alta, pr.programa_id,
               g.codigo AS programa, g.nombre AS programa_nombre, g.pais,
               pr.vive_en_destino, pr.orientadora_id, m.nombre AS orientadora
        FROM profe pr JOIN programa g ON g.id = pr.programa_id
        LEFT JOIN miembro_equipo m ON m.id = pr.orientadora_id
        WHERE pr.id = %s
        """,
        (profe_id,),
    ).fetchone()
    if fila is None:
        raise HTTPException(404, "Profe no encontrada")
    return fila


@router.get("/profes/{profe_id}")
def ver_profe(conn: Conn, profe_id: UUID) -> dict:
    """Ficha de la profe: todos los pasos de su programa con su estado actual."""
    profe = _profe_o_404(conn, profe_id)
    profe["pasos"] = conn.execute(
        """
        SELECT p.id, p.codigo, p.nombre, p.orden, p.responsable, p.depende_de_externo,
               coalesce(s.estado, 'pendiente') AS estado, s.fecha_real,
               (b.paso_id IS NOT NULL) AS bloqueado
        FROM paso p
        LEFT JOIN v_estado_paso s ON s.paso_id = p.id AND s.profe_id = %(id)s
        LEFT JOIN v_paso_bloqueado b ON b.paso_id = p.id AND b.profe_id = %(id)s
        WHERE p.programa_id = %(programa_id)s
        ORDER BY p.orden
        """,
        {"id": profe_id, "programa_id": profe["programa_id"]},
    ).fetchall()
    profe["eventos"] = conn.execute(
        """
        SELECT e.id, p.nombre AS paso, e.estado, e.fecha_real, e.fecha_registro,
               e.origen, e.nota
        FROM evento_paso e JOIN paso p ON p.id = e.paso_id
        WHERE e.profe_id = %s
        ORDER BY e.fecha_registro DESC, e.id DESC
        LIMIT 50
        """,
        (profe_id,),
    ).fetchall()
    return profe


@router.post("/profes", status_code=201)
def crear_profe(conn: Conn, datos: ProfeNueva) -> dict:
    """Alta de una profe. Si no se da código, se asigna el siguiente libre (P0001, P0002…)."""
    programa = conn.execute(
        "SELECT id, activo FROM programa WHERE id = %s", (datos.programa_id,)
    ).fetchone()
    if programa is None:
        raise HTTPException(422, f"Programa desconocido: {datos.programa_id}")
    if not programa["activo"]:
        raise HTTPException(422, "El programa está desactivado: no admite altas nuevas")

    codigo = datos.codigo
    if codigo is None:
        conn.execute("LOCK TABLE profe IN SHARE ROW EXCLUSIVE MODE")
        siguiente = conn.execute(
            """
            SELECT coalesce(max(substring(codigo FROM 2)::int), 0) + 1 AS n
            FROM profe WHERE codigo ~ '^P\\d{4}$'
            """
        ).fetchone()["n"]
        codigo = f"P{siguiente:04d}"

    try:
        fila = conn.execute(
            """
            INSERT INTO profe (codigo, programa_id, fecha_alta)
            VALUES (%s, %s, coalesce(%s, CURRENT_DATE))
            RETURNING id, codigo
            """,
            (codigo, programa["id"], datos.fecha_alta),
        ).fetchone()
    except psycopg.errors.UniqueViolation as exc:
        raise HTTPException(409, f"Ya existe una profe con el código {codigo}") from exc
    return fila


@router.patch("/profes/{profe_id}")
def editar_profe(conn: Conn, profe_id: UUID, datos: ProfeCambios) -> dict:
    """Edita los datos de seguimiento de la profe (los personales van aparte)."""
    profe = _profe_o_404(conn, profe_id)
    cambios = datos.model_dump(exclude_unset=True)
    nuevo_programa = cambios.get("programa_id")
    if nuevo_programa is not None and nuevo_programa != profe["programa_id"]:
        _puede_cambiar_de_programa(conn, profe_id, nuevo_programa)
    actualizar(conn, "profe", {"id": profe_id}, cambios)
    return _profe_o_404(conn, profe_id)


def _puede_cambiar_de_programa(conn: psycopg.Connection, profe_id: UUID, programa_id: int):
    # Sus eventos son de pasos del programa actual: moverla rompería su historial.
    if conn.execute(
        "SELECT 1 FROM evento_paso WHERE profe_id = %s LIMIT 1", (profe_id,)
    ).fetchone():
        raise HTTPException(
            422, "Ya tiene pasos registrados en su programa: no se puede cambiar de programa"
        )
    destino = conn.execute("SELECT activo FROM programa WHERE id = %s", (programa_id,)).fetchone()
    if destino is None:
        raise HTTPException(422, f"Programa desconocido: {programa_id}")
    if not destino["activo"]:
        raise HTTPException(422, "El programa está desactivado: no admite profes nuevas")


@router.post("/profes/{profe_id}/eventos", status_code=201)
def registrar_evento(conn: Conn, profe_id: UUID, datos: EventoNuevo) -> dict:
    """Apunta un cambio de estado de un paso. Nunca se edita: siempre es un evento nuevo."""
    profe = _profe_o_404(conn, profe_id)
    paso = conn.execute("SELECT programa_id FROM paso WHERE id = %s", (datos.paso_id,)).fetchone()
    if paso is None or paso["programa_id"] != profe["programa_id"]:
        raise HTTPException(422, "Ese paso no es del programa de la profe")
    if datos.estado == "hecho" and datos.fecha_real is None:
        datos.fecha_real = date.today()

    return conn.execute(
        """
        INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, origen, nota)
        VALUES (%s, %s, %s, %s, 'equipo', %s)
        RETURNING id, paso_id, estado, fecha_real, fecha_registro
        """,
        (profe_id, datos.paso_id, datos.estado, datos.fecha_real, datos.nota),
    ).fetchone()
