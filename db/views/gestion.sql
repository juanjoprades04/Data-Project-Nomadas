-- Cargar tras schema.sql y seed.sql en el esquema de la aplicación.
-- No se cambia el catálogo ni se escribe en las tablas de seguimiento.
-- La fecha de referencia solo fija el reloj, no reconstruye estados pasados.
CREATE OR REPLACE VIEW v_gestion_reloj AS
SELECT COALESCE(NULLIF(current_setting('gestion.fecha_referencia', true), '')::date,
                CURRENT_DATE) AS fecha;

-- Una transición efectiva por cambio de estado, fecha o precisión.
-- El orden de registro coincide con v_estado_paso, incluido el desempate.
CREATE OR REPLACE VIEW v_gestion_duraciones AS
WITH marcas AS (
    SELECT e.*,
           ROW(estado, fecha_real, fecha_aproximada) IS DISTINCT FROM
           ROW(lag(estado) OVER w, lag(fecha_real) OVER w,
               lag(fecha_aproximada) OVER w) AS cambio
    FROM evento_paso e
    WINDOW w AS (PARTITION BY profe_id, paso_id ORDER BY fecha_registro, id)
), tramos AS (
    SELECT profe_id, paso_id, estado, fecha_real, fecha_aproximada,
           lag(estado) OVER w AS previo,
           lag(estado, 2) OVER w AS anterior,
           lag(fecha_real) OVER w AS fecha_previa,
           lag(fecha_aproximada) OVER w AS aproximada_previa,
           lead(id) OVER w AS siguiente
    FROM marcas WHERE cambio
    WINDOW w AS (PARTITION BY profe_id, paso_id ORDER BY fecha_registro, id)
), calidad AS (
    SELECT t.*, r.fecha,
           CASE
             WHEN t.estado NOT IN ('en_curso','hecho') THEN 'sin_tramo'
             WHEN t.fecha_real IS NULL THEN 'sin_fecha'
             WHEN t.fecha_aproximada THEN 'aproximada'
             WHEN t.fecha_real NOT BETWEEN pr.fecha_alta AND r.fecha THEN 'incoherente'
             WHEN t.fecha_real < t.fecha_previa THEN 'fuera_de_orden'
             WHEN t.estado = 'en_curso' AND t.previo IS NOT NULL
                  AND t.previo <> 'pendiente' THEN 'revisar_inicio'
             WHEN t.estado = 'hecho' AND t.previo IS DISTINCT FROM 'en_curso' THEN 'sin_inicio'
             WHEN t.estado = 'hecho' AND t.anterior IS NOT NULL
                  AND t.anterior <> 'pendiente' THEN 'revisar_inicio'
             WHEN t.estado = 'hecho' AND t.fecha_previa IS NULL THEN 'sin_inicio'
             WHEN t.estado = 'hecho' AND t.aproximada_previa THEN 'aproximada'
             WHEN t.estado = 'hecho' AND t.fecha_previa < pr.fecha_alta THEN 'incoherente'
             ELSE 'valido'
           END AS calidad
    FROM tramos t
    JOIN profe pr ON pr.id = t.profe_id
    JOIN paso p ON p.id = t.paso_id AND p.programa_id = pr.programa_id
    CROSS JOIN v_gestion_reloj r
    WHERE siguiente IS NULL
)
SELECT profe_id, paso_id, calidad,
       CASE WHEN calidad = 'valido' THEN
           CASE WHEN estado = 'hecho' THEN fecha_previa ELSE fecha_real END
       END AS fecha_inicio,
       CASE WHEN estado = 'hecho' THEN fecha_real END AS fecha_fin_registrada,
       CASE WHEN calidad = 'valido' AND estado = 'hecho'
            THEN fecha_real - fecha_previa END AS duracion_dias,
       CASE WHEN calidad = 'valido' AND estado = 'en_curso'
            THEN fecha - fecha_real END AS dias_transcurridos
FROM calidad;

-- La fuente de cada entorno debe ser única. El origen por sí solo no
-- permite distinguir un registro operativo de uno de demostración.
CREATE OR REPLACE VIEW v_gestion_fuente AS
SELECT CASE WHEN bool_or(origen = 'importacion') AND bool_or(origen <> 'importacion')
                THEN 'mixta'
            WHEN bool_or(origen = 'importacion') THEN 'importada'
            WHEN count(*) = 0 THEN 'vacia'
            ELSE 'local' END AS fuente
FROM evento_paso;

-- La MV compartida mide intervalos entre hitos. Se conserva esa métrica
-- y se calcula otra distribución solo para pares de inicio y fin reales.
CREATE OR REPLACE VIEW v_gestion_referencias AS
WITH hitos AS (
    SELECT paso_id, count(*) AS n, avg(dias) AS media
    FROM v_duracion_paso WHERE dias >= 0 GROUP BY paso_id
), observadas AS (
    SELECT paso_id, count(*) AS n, avg(duracion_dias) AS media,
           percentile_cont(ARRAY[0.25,0.50,0.75,0.90])
               WITHIN GROUP (ORDER BY duracion_dias) AS percentiles
    FROM v_gestion_duraciones
    WHERE duracion_dias IS NOT NULL
    GROUP BY paso_id
)
SELECT pg.pais, pg.id AS programa_id, pg.nombre AS programa,
       p.id AS paso_id, p.nombre AS paso, f.fuente,
       coalesce(o.n, 0) AS n, o.media, o.percentiles[1] AS p25,
       o.percentiles[2] AS p50, o.percentiles[3] AS p75, o.percentiles[4] AS p90,
       m.n AS n_hitos, CASE WHEN m.n IS NOT NULL THEN h.media END AS media_hitos,
       m.p25 AS p25_hitos, m.p50 AS p50_hitos, m.p75 AS p75_hitos, m.p90 AS p90_hitos
FROM paso p
JOIN programa pg ON pg.id = p.programa_id
CROSS JOIN v_gestion_fuente f
LEFT JOIN observadas o ON o.paso_id = p.id AND f.fuente = 'local'
LEFT JOIN hitos h ON h.paso_id = p.id AND f.fuente IN ('local','importada')
LEFT JOIN mv_referencia_paso m ON m.paso_id = p.id AND m.n = h.n;

-- Última entrega por tipo. No exponer nombre de fichero, URI ni comentarios.
CREATE OR REPLACE VIEW v_gestion_documentos AS
SELECT pr.id AS profe_id, p.id AS paso_id, t.codigo AS tipo,
       CASE WHEN d.id IS NULL THEN 'falta'
            WHEN d.estado <> 'aprobado' THEN d.estado::text
            WHEN t.caduca_en_dias IS NOT NULL AND d.fecha_emision IS NULL THEN 'sin_emision'
            WHEN d.fecha_emision > r.fecha THEN 'revisar_emision'
            WHEN d.fecha_emision + t.caduca_en_dias <= r.fecha THEN 'caducado'
            ELSE 'aprobado' END AS situacion
FROM profe pr
JOIN paso p ON p.programa_id = pr.programa_id
JOIN paso_documento_requerido req ON req.paso_id = p.id AND req.obligatorio
JOIN tipo_documento t ON t.id = req.tipo_documento_id
CROSS JOIN v_gestion_reloj r
LEFT JOIN LATERAL (
    SELECT id, estado, fecha_emision FROM documento
    WHERE profe_id = pr.id AND tipo_documento_id = t.id
      AND (paso_id = p.id OR paso_id IS NULL)
    ORDER BY created_at DESC, id DESC LIMIT 1
) d ON true;

CREATE OR REPLACE VIEW v_gestion_pasos AS
WITH docs AS (
    SELECT profe_id, paso_id, array_agg(tipo || ' (' || situacion || ')' ORDER BY tipo) AS pendientes
    FROM v_gestion_documentos WHERE situacion <> 'aprobado'
    GROUP BY profe_id, paso_id
)
SELECT pr.id AS profe_id, pr.codigo, pg.pais, pg.id AS programa_id, pg.nombre AS programa,
       pr.estado AS estado_general, pr.orientadora_id, p.id AS paso_id, p.orden, p.nombre AS paso,
       p.responsable, p.depende_de_externo, coalesce(s.estado, 'pendiente') AS estado,
       s.estado IS NULL AS sin_evento, s.fecha_registro AS ultimo_registro,
       d.fecha_inicio, d.fecha_fin_registrada, d.duracion_dias, d.dias_transcurridos,
       coalesce(d.calidad, 'sin_evento') AS calidad,
       b.paso_id IS NOT NULL AS faltan_requisitos,
       coalesce(b.faltan, '{}'::int[]) AS faltan_ids,
       ARRAY(SELECT q.nombre FROM paso q WHERE q.id = ANY(b.faltan) ORDER BY q.orden) AS requisitos,
       coalesce(doc.pendientes, '{}'::text[]) AS documentos_pendientes,
       CASE WHEN s.estado IN ('hecho','no_aplica') THEN s.estado::text
            WHEN b.paso_id IS NOT NULL THEN 'bloqueado'
            WHEN s.estado = 'en_curso' THEN 'en_curso'
            ELSE 'disponible' END AS situacion
FROM profe pr
JOIN programa pg ON pg.id = pr.programa_id
JOIN paso p ON p.programa_id = pg.id
LEFT JOIN v_estado_paso s ON s.profe_id = pr.id AND s.paso_id = p.id
LEFT JOIN v_paso_bloqueado b ON b.profe_id = pr.id AND b.paso_id = p.id
LEFT JOIN v_gestion_duraciones d ON d.profe_id = pr.id AND d.paso_id = p.id
LEFT JOIN docs doc ON doc.profe_id = pr.id AND doc.paso_id = p.id;

CREATE OR REPLACE VIEW v_gestion_ritmo AS
SELECT p.*, r.n, r.p75, r.p90,
       CASE WHEN p.estado_general <> 'activa' OR p.situacion <> 'en_curso' THEN NULL
            WHEN p.dias_transcurridos IS NULL OR r.n < 5 THEN 'SIN_DATOS'
            WHEN p.dias_transcurridos > r.p90 THEN 'PARADO'
            WHEN p.dias_transcurridos > r.p75 THEN 'LENTO'
            ELSE 'NORMAL' END AS ritmo
FROM v_gestion_pasos p JOIN v_gestion_referencias r USING (paso_id);

CREATE OR REPLACE VIEW v_gestion_acciones AS
SELECT codigo, profe_id, pais, programa, paso_id, orden, paso, situacion,
       responsable, depende_de_externo, requisitos, documentos_pendientes,
       CASE WHEN situacion = 'bloqueado' AND estado = 'en_curso' THEN 'Revisar prerrequisitos'
            WHEN situacion = 'bloqueado' THEN 'Completar requisitos'
            WHEN situacion = 'disponible' THEN 'Iniciar paso'
            WHEN cardinality(documentos_pendientes) > 0 THEN 'Resolver documentación'
            ELSE 'Continuar paso' END AS accion
FROM v_gestion_pasos
WHERE estado_general = 'activa' AND situacion NOT IN ('hecho','no_aplica');

-- Los bloqueados son un subconjunto de los pasos sin completar.
CREATE OR REPLACE VIEW v_gestion_progreso AS
WITH totales AS (
    SELECT pr.id AS profe_id, pr.codigo, pg.pais, pg.id AS programa_id,
           pg.nombre AS programa, pr.estado AS estado_general,
           max(g.ultimo_registro) AS ultimo_registro,
           count(*) FILTER (WHERE g.estado <> 'no_aplica') AS aplicables,
           count(*) FILTER (WHERE g.estado = 'hecho') AS completados,
           count(*) FILTER (WHERE g.estado = 'pendiente') AS pendientes,
           count(*) FILTER (WHERE g.estado = 'en_curso') AS en_curso,
           count(*) FILTER (WHERE g.situacion = 'bloqueado') AS bloqueados,
           count(*) FILTER (WHERE g.estado = 'no_aplica') AS no_aplicables,
           coalesce(array_agg(g.paso ORDER BY g.orden)
               FILTER (WHERE g.estado = 'en_curso'), '{}'::text[]) AS pasos_actuales,
           coalesce(array_agg(g.paso ORDER BY g.orden)
               FILTER (WHERE g.situacion = 'disponible' AND pr.estado = 'activa'), '{}'::text[]) AS disponibles,
           count(*) FILTER (WHERE g.ritmo = 'SIN_DATOS') AS sin_referencia,
           CASE WHEN pr.estado <> 'activa' THEN NULL
                WHEN bool_or(g.ritmo = 'PARADO') THEN 'PARADO'
                WHEN bool_or(g.ritmo = 'LENTO') THEN 'LENTO'
                WHEN bool_or(g.ritmo = 'NORMAL') THEN 'NORMAL'
                ELSE 'SIN_DATOS' END AS ritmo
    FROM profe pr JOIN programa pg ON pg.id = pr.programa_id
    LEFT JOIN v_gestion_ritmo g ON g.profe_id = pr.id
    GROUP BY pr.id, pg.id
)
SELECT t.*, round(100.0 * completados / nullif(aplicables, 0), 2) AS porcentaje_aplicables
FROM totales t;

CREATE OR REPLACE VIEW v_gestion_alertas AS
SELECT * FROM v_gestion_progreso WHERE ritmo IN ('LENTO','PARADO');

CREATE OR REPLACE VIEW v_gestion_cuellos_botella AS
WITH activos AS (
    SELECT paso_id, count(*) AS activos, count(*) FILTER (WHERE ritmo <> 'SIN_DATOS') AS evaluables,
           count(*) FILTER (WHERE ritmo IN ('LENTO','PARADO')) AS retrasados
    FROM v_gestion_ritmo WHERE ritmo IS NOT NULL GROUP BY paso_id
), impedimentos AS (
    SELECT req AS paso_id, count(DISTINCT g.profe_id) AS expedientes_bloqueados
    FROM v_gestion_pasos g CROSS JOIN LATERAL unnest(g.faltan_ids) AS req
    WHERE g.estado_general = 'activa' AND g.situacion = 'bloqueado'
    GROUP BY req
)
SELECT r.*, coalesce(a.activos,0) AS activos, coalesce(a.evaluables,0) AS evaluables,
       coalesce(a.retrasados,0) AS retrasados,
       round(100.0 * a.retrasados / nullif(a.evaluables,0), 2) AS porcentaje_retrasados,
       coalesce(i.expedientes_bloqueados,0) AS expedientes_bloqueados
FROM v_gestion_referencias r
LEFT JOIN activos a USING (paso_id)
LEFT JOIN impedimentos i USING (paso_id);

-- Solo hay un expediente por profe. Ocultar el resumen en bases de importación
-- porque el ETL asigna 'finalizada' por convenio incluso sin evidencia de cierre.
CREATE OR REPLACE VIEW v_gestion_resumen AS
SELECT count(DISTINCT profe_id) AS profesores,
       count(*) FILTER (WHERE estado_general = 'activa') AS expedientes_activos,
       count(*) FILTER (WHERE estado_general = 'finalizada') AS finalizados,
       count(*) FILTER (WHERE estado_general = 'pausada') AS pausados,
       count(*) FILTER (WHERE estado_general = 'abandono') AS abandonados,
       count(*) FILTER (WHERE ritmo = 'NORMAL') AS normales,
       count(*) FILTER (WHERE ritmo = 'LENTO') AS lentos,
       count(*) FILTER (WHERE ritmo = 'PARADO') AS parados,
       count(*) FILTER (WHERE ritmo = 'SIN_DATOS') AS sin_datos
FROM v_gestion_progreso
HAVING (SELECT fuente FROM v_gestion_fuente) IN ('local','vacia');
