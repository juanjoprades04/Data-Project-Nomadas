"""El recorrido de una profe: los pasos de su programa con su estado.

Lo usan la ficha de la gestión (GET /profes/{id}) y la vista de la profesora
(GET /mi/recorrido), así las dos enseñan siempre lo mismo.
"""

from uuid import UUID

import psycopg


def pasos(conn: psycopg.Connection, profe_id: UUID, programa_id: int) -> list[dict]:
    """Cada paso del programa, en orden, con su estado actual (el del último evento) y,
    si está bloqueado, los nombres de los pasos que le faltan."""
    return conn.execute(
        """
        SELECT p.id, p.codigo, p.nombre, p.descripcion, p.orden, p.responsable,
               p.depende_de_externo,
               coalesce(s.estado, 'pendiente') AS estado, s.fecha_real,
               (b.paso_id IS NOT NULL) AS bloqueado,
               coalesce(
                 (SELECT array_agg(r.nombre ORDER BY r.orden)
                    FROM paso r WHERE r.id = ANY (b.faltan)),
                 '{}') AS faltan
        FROM paso p
        LEFT JOIN v_estado_paso s ON s.paso_id = p.id AND s.profe_id = %(profe)s
        LEFT JOIN v_paso_bloqueado b ON b.paso_id = p.id AND b.profe_id = %(profe)s
        WHERE p.programa_id = %(programa)s
        ORDER BY p.orden
        """,
        {"profe": profe_id, "programa": programa_id},
    ).fetchall()
