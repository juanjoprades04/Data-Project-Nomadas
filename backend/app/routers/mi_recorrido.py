"""Vista de la profesora: su recorrido, como el seguimiento de un paquete.

La profe sale de la sesión (DeLaProfe), nunca de la URL: no hay forma de pedir el
recorrido de otra. No lleva el ritmo (normal, lento, parado): es analítica del equipo.
"""

from fastapi import APIRouter

from app.db import Conn
from app.permisos import DeLaProfe
from app.recorrido import pasos

router = APIRouter(prefix="/mi", tags=["vista de la profesora"])

HECHO = {"hecho", "no_aplica"}


@router.get("/recorrido")
def mi_recorrido(conn: Conn, yo: DeLaProfe) -> dict:
    """Su programa, su orientadora (a quién avisar) y sus pasos en orden, con su estado y,
    si están bloqueados, qué les falta. `ahora` son los pasos que puede hacer ya: ni
    hechos ni bloqueados."""
    recorrido = conn.execute(
        """
        SELECT pr.codigo, pr.estado, pr.fecha_alta,
               g.codigo AS programa, g.nombre AS programa_nombre,
               g.pais, pa.nombre AS pais_nombre,
               m.nombre AS orientadora, m.email AS orientadora_email,
               pr.programa_id
        FROM profe pr
        JOIN programa g ON g.id = pr.programa_id
        JOIN pais pa ON pa.codigo = g.pais
        LEFT JOIN miembro_equipo m ON m.id = pr.orientadora_id
        WHERE pr.id = %s
        """,
        (yo.id,),
    ).fetchone()
    lista = pasos(conn, yo.id, recorrido.pop("programa_id"))
    recorrido["pasos"] = lista
    recorrido["pasos_hechos"] = sum(p["estado"] in HECHO for p in lista)
    recorrido["pasos_total"] = len(lista)
    recorrido["ahora"] = [p["id"] for p in lista if p["estado"] not in HECHO and not p["bloqueado"]]
    return recorrido
