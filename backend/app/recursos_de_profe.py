"""Los recursos de una profe: los de su paso actual y los que el equipo le ha asignado.

Lo usan la gestión (GET /profes/{id}/recursos) y la vista de la profesora
(GET /mi/recursos), así las dos enseñan siempre lo mismo.
"""

from uuid import UUID

import psycopg


def de_la_profe(conn: psycopg.Connection, profe_id: UUID) -> list[dict]:
    """`origen` dice por qué lo tiene: 'asignado' (a mano, con su nota) o 'paso' (es del
    paso en el que está ahora). Si un recurso está por las dos vías, sale una vez, como
    asignado. Primero los asignados, del más reciente al más antiguo."""
    return conn.execute(
        """
        SELECT * FROM (
            SELECT DISTINCT ON (r.id)
                   r.id, r.titulo, r.tipo, r.url, r.paso_id, x.origen, x.nota,
                   x.asignado_en, m.nombre AS asignado_por
            FROM (
                SELECT recurso_id, 'asignado' AS origen, nota, asignado_en, asignado_por
                FROM profe_recurso WHERE profe_id = %(id)s
                UNION ALL
                SELECT r.id, 'paso', NULL, NULL, NULL
                FROM v_panel_equipo v JOIN recurso r ON r.paso_id = v.paso_id
                WHERE v.profe_id = %(id)s
            ) x
            JOIN recurso r ON r.id = x.recurso_id
            LEFT JOIN miembro_equipo m ON m.id = x.asignado_por
            ORDER BY r.id, (x.origen = 'asignado') DESC
        ) t
        ORDER BY (origen = 'asignado') DESC, asignado_en DESC NULLS LAST, titulo
        """,
        {"id": profe_id},
    ).fetchall()
