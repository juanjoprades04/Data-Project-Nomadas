"""Analítica para la administradora: solo lectura sobre las vistas de gestión
(db/views/gestion.sql, documentadas en docs/gestion.md) y el recálculo de los ritmos.
"""

from uuid import UUID

from fastapi import APIRouter, HTTPException
from psycopg import Connection, sql

from app.db import Conn
from app.permisos import SOLO_ADMIN

router = APIRouter(prefix="/analitica", tags=["analítica"])


def _vista(
    conn: Connection, vista: str, orden: str, pais: str | None = None, **filtros
) -> list[dict]:
    """SELECT sobre una vista con filtros de igualdad opcionales. `vista`, `orden` y los
    nombres de filtro vienen siempre del código; los valores van como parámetros."""
    condiciones = {k: v for k, v in filtros.items() if v is not None}
    if pais is not None:
        condiciones["pais"] = pais.upper()
    where = sql.SQL(" AND ").join(
        sql.SQL("{} = {}").format(sql.Identifier(k), sql.Placeholder(k)) for k in condiciones
    )
    consulta = sql.SQL("SELECT * FROM {vista} {where} ORDER BY {orden}").format(
        vista=sql.Identifier(vista),
        where=sql.SQL("WHERE ") + where if condiciones else sql.SQL(""),
        orden=sql.SQL(orden),
    )
    return conn.execute(consulta, condiciones).fetchall()


@router.get("/resumen")
def resumen(conn: Conn) -> dict:
    """Totales: profes, expedientes por estado y profes por ritmo."""
    return conn.execute("SELECT * FROM v_gestion_resumen").fetchone()


@router.get("/progreso")
def progreso(conn: Conn, pais: str | None = None, programa_id: int | None = None) -> list[dict]:
    """Por profe: avance, pasos en curso, disponibles, bloqueados y ritmo."""
    return _vista(conn, "v_gestion_progreso", "codigo", pais, programa_id=programa_id)


@router.get("/alertas")
def alertas(conn: Conn, pais: str | None = None, programa_id: int | None = None) -> list[dict]:
    """Profes activas con ritmo lento o parado."""
    return _vista(conn, "v_gestion_alertas", "codigo", pais, programa_id=programa_id)


@router.get("/cuellos-botella")
def cuellos_botella(
    conn: Conn, pais: str | None = None, programa_id: int | None = None
) -> list[dict]:
    """Por paso: cuánto se tarda, cuántas van con retraso y cuántas dependen de él."""
    return _vista(
        conn, "v_gestion_cuellos_botella", "programa_id, paso_id", pais, programa_id=programa_id
    )


@router.get("/referencias")
def referencias(conn: Conn, pais: str | None = None, programa_id: int | None = None) -> list[dict]:
    """Duraciones de referencia por paso: muestra, media y percentiles."""
    return _vista(
        conn, "v_gestion_referencias", "programa_id, paso_id", pais, programa_id=programa_id
    )


@router.get("/profes/{profe_id}/pasos")
def pasos_de_la_profe(conn: Conn, profe_id: UUID) -> list[dict]:
    """Cada paso de la profe con su situación, fechas, requisitos y documentos pendientes."""
    return _con_404(_vista(conn, "v_gestion_pasos", "orden", profe_id=profe_id))


@router.get("/profes/{profe_id}/acciones")
def acciones_de_la_profe(conn: Conn, profe_id: UUID) -> list[dict]:
    """Qué hay que hacer ahora con la profe y por qué está bloqueado lo demás."""
    if conn.execute("SELECT 1 FROM profe WHERE id = %s", (profe_id,)).fetchone() is None:
        raise HTTPException(404, "Profe no encontrada")
    return _vista(conn, "v_gestion_acciones", "orden", profe_id=profe_id)


@router.post("/recalcular-ritmos", dependencies=SOLO_ADMIN)
def recalcular_ritmos(conn: Conn) -> dict:
    """Recalcula las duraciones de referencia (percentiles) con los datos actuales.
    Hace falta tras registrar muchos pasos o cargar el histórico."""
    conn.execute("REFRESH MATERIALIZED VIEW mv_referencia_paso")
    n = conn.execute("SELECT count(*) AS n FROM mv_referencia_paso").fetchone()["n"]
    return {"pasos_con_referencia": n}


def _con_404(filas: list[dict]) -> list[dict]:
    # Toda profe tiene al menos un paso en v_gestion_pasos: vacío = no existe.
    if not filas:
        raise HTTPException(404, "Profe no encontrada")
    return filas
