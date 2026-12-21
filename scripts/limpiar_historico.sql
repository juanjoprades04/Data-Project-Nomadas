-- ============================================================================
-- limpiar_historico.sql
-- historico_raw (texto tal cual del fichero)  ->  profe + evento_paso (limpio)
--
-- Uso (lo lanza también `cargar_historico.py --limpiar`):
--     psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f scripts/limpiar_historico.sql
--
-- Todo va en UNA transacción: si algo falla, no queda nada a medias.
-- Se puede repetir: no duplica profes ni eventos ya importados.
-- evento_paso es un log inmutable: este script solo hace INSERT, nunca UPDATE/DELETE.
--
-- Qué hace, por orden:
--   1. Normaliza el texto y lee las fechas (varios formatos, sin romper si hay basura).
--   2. Descarta lo inservible y dice por qué.
--   3. Quita duplicados.
--   4. Marca (no borra) lo dudoso: fechas aproximadas y pasos en otro orden.
--   5. Crea las profes y sus eventos.
--   6. REFRESH MATERIALIZED VIEW mv_referencia_paso y muestra el resumen de calidad.
--
-- DECISIONES que conviene confirmar en equipo (todas están en este fichero):
--   A. «Empieza con nosotras» NO es un evento: es profe.fecha_alta (la vista v_duracion_paso ya
--      parte de ahí para medir el primer paso).
--   B. El fichero trae HITOS con fecha, no los pasos del catálogo. La tabla h_pasos (sección 1) dice
--      a qué paso del catálogo corresponde cada hito. Es una PROPUESTA: los códigos de paso
--      son los que supongo del seed; si no existen, el script se para y los lista.
--      Un hito sin paso equivalente se descarta con motivo «paso_sin_equivalente_en_catalogo».
--   C. 'primaria y secundaria' (así viene en el fichero) se carga como programa 'primaria'.
--   D. fiabilidad media -> fecha_aproximada = true. baja (dudosa) -> también aproximada.
--      Todo lo que no sea 'alta' queda anotado en evento_paso.nota.
--   E. Paso en otro orden (p. ej. oferta antes del número del Teaching Council): puede ser real
--      o error de fecha. NO se descarta: se anota en nota («paso_fuera_de_orden»).
--   F. Las profes históricas se crean con estado 'finalizada' para que no aparezcan como
--      "paradas" en v_panel_equipo (sus fechas están movidas, no sirven para comparar con hoy).
--   G. Mismo paso dos veces para una profe: se queda la de mejor fiabilidad y, a igualdad, la más antigua.
-- ============================================================================

\set ON_ERROR_STOP on
BEGIN;

-- ---------------------------------------------------------------------------
-- 0. Funciones auxiliares (temporales: desaparecen al cerrar la sesión)
-- ---------------------------------------------------------------------------

-- Texto -> clave comparable: minúsculas, sin tildes, espacios colapsados.
CREATE FUNCTION pg_temp.clave(t text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT translate(lower(btrim(regexp_replace(coalesce(t, ''), '\s+', ' ', 'g'))),
                     'àáâäèéêëìíîïòóôöùúûüñ', 'aaaaeeeeiiiioooouuuun')
$$;

-- Texto -> fecha, o NULL si no se entiende / no existe (p. ej. 2025-02-30).
-- Acepta: 2025-07-22 | 2025-07-22 00:00:00 | 22/07/2025 | 22-07-2025 | 22.07.2025
--         | número de serie de Excel (p. ej. 45860).  dd/mm/aaaa, nunca mm/dd.
CREATE FUNCTION pg_temp.parse_fecha(t text) RETURNS date LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
    s text := btrim(coalesce(t, ''));
    m text[];
BEGIN
    IF s ~ '^\d{4}-\d{1,2}-\d{1,2}([ T].*)?$' THEN
        m := regexp_match(s, '^(\d{4})-(\d{1,2})-(\d{1,2})');
        RETURN make_date(m[1]::int, m[2]::int, m[3]::int);
    ELSIF s ~ '^\d{1,2}[/.-]\d{1,2}[/.-]\d{4}$' THEN
        m := regexp_match(s, '^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$');
        RETURN make_date(m[3]::int, m[2]::int, m[1]::int);
    ELSIF s ~ '^\d{5}$' THEN
        RETURN date '1899-12-30' + s::int;
    END IF;
    RETURN NULL;
EXCEPTION WHEN others THEN
    RETURN NULL;   -- mes 13, día 31 de abril, etc.
END
$$;

-- ---------------------------------------------------------------------------
-- 1. Hitos del fichero -> pasos del catálogo   (DECISIÓN B: PROPUESTA, revisar)
--    programa / paso_codigo son los códigos de las tablas programa y paso.
--    orden = orden del recorrido de HITOS (sirve para detectar pasos en otro orden).
--    es_alta = el hito «Empieza con nosotras» (va a profe.fecha_alta, no a evento_paso).
--    paso_codigo NULL (y no es_alta) = no hay paso equivalente en el catálogo.
-- ---------------------------------------------------------------------------
CREATE TEMP TABLE h_pasos (programa text, paso_clave text, paso text, orden int, es_alta boolean, paso_codigo text);
INSERT INTO h_pasos VALUES
  ('creche',   'empieza con nosotras',                 'Empieza con nosotras',                   1, true,  NULL),
  ('creche',   'primer contacto con creches',          'Primer contacto con crèches',            2, false, 'cv_carta'),
  ('creche',   'primera entrevista',                   'Primera entrevista',                     3, false, 'busqueda'),
  ('creche',   'primera oferta',                       'Primera oferta',                         4, false, 'oferta_papeles'),
  ('creche',   'llega a irlanda',                      'Llega a Irlanda',                        5, false, 'mudanza'),
  ('creche',   'empieza a trabajar',                   'Empieza a trabajar',                     6, false, 'llegada'),
  ('primaria', 'empieza con nosotras',                 'Empieza con nosotras',                   1, true,  NULL),
  ('primaria', 'envia la solicitud al teaching council',  'Envía la solicitud al Teaching Council',  2, false, 'solicitud_tc'),
  ('primaria', 'recibe su numero del teaching council',   'Recibe su número del Teaching Council',   3, false, 'espera_numero'),
  ('primaria', 'primera oferta',                       'Primera oferta',                         4, false, 'busqueda'),
  ('primaria', 'llega a irlanda',                      'Llega a Irlanda',                        5, false, 'mudanza_alta'),
  ('primaria', 'empieza a trabajar',                   'Empieza a trabajar',                     6, false, NULL);

-- Si el mapeo apunta a un paso que no existe en el catálogo, paramos y lo decimos.
DO $$
DECLARE faltan text;
BEGIN
    SELECT string_agg(h.programa || '/' || h.paso_codigo, ', ') INTO faltan
    FROM h_pasos h
    WHERE h.paso_codigo IS NOT NULL
      AND NOT EXISTS (SELECT 1 FROM paso p JOIN programa g ON g.id = p.programa_id
                      WHERE g.codigo = h.programa AND p.codigo = h.paso_codigo);
    IF faltan IS NOT NULL THEN
        RAISE EXCEPTION 'Mapeo de pasos (h_pasos, sección 1): no existen en el catálogo: %', faltan;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM programa WHERE codigo IN ('creche', 'primaria')) THEN
        RAISE EXCEPTION 'Faltan los programas creche / primaria en la tabla programa.';
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 2. Normalizar cada fila cruda
-- ---------------------------------------------------------------------------
CREATE TEMP TABLE h_norm AS
SELECT r.id                                                  AS raw_id,
       NULLIF(btrim(regexp_replace(coalesce(r.id_profe, ''), '\s+', ' ', 'g')), '') AS profe,
       CASE pg_temp.clave(r.programa)
            WHEN 'creche'                THEN 'creche'
            WHEN 'primaria y secundaria' THEN 'primaria'      -- decisión C
            WHEN 'primaria'              THEN 'primaria'
       END                                                   AS programa,
       pg_temp.clave(r.paso)                                 AS paso_clave,
       NULLIF(btrim(coalesce(r.fecha, '')), '') IS NULL      AS fecha_vacia,
       pg_temp.parse_fecha(r.fecha)                          AS fecha,
       pg_temp.parse_fecha(r.fecha_inicio)                   AS inicio,
       CASE pg_temp.clave(r.fiabilidad)
            WHEN 'alta'  THEN 'alta'
            WHEN 'media' THEN 'media'
            WHEN 'baja'  THEN 'baja'
       END                                                   AS fiabilidad,
       pg_temp.clave(r.fiabilidad) NOT IN ('alta','media','baja') AS fiabilidad_rara
FROM historico_raw r;

-- Si una profe sale con dos programas distintos, manda el más frecuente.
CREATE TEMP TABLE h_programa_profe AS
SELECT DISTINCT ON (profe) profe, programa
FROM (SELECT profe, programa, count(*) AS n FROM h_norm
      WHERE profe IS NOT NULL AND programa IS NOT NULL GROUP BY 1, 2) x
ORDER BY profe, n DESC, programa;

-- ---------------------------------------------------------------------------
-- 3. Motivo de descarte por fila (el primero que aplique)
-- ---------------------------------------------------------------------------
CREATE TEMP TABLE h_motivo AS
SELECT n.*,
       p.paso, p.orden, p.es_alta, p.paso_codigo,
       CASE
         WHEN n.profe IS NULL                                  THEN 'profe_vacio'
         WHEN n.programa IS NULL                               THEN 'programa_no_reconocido'
         WHEN pp.programa IS DISTINCT FROM n.programa          THEN 'programa_incoherente_con_la_profe'
         WHEN p.paso IS NULL AND EXISTS (SELECT 1 FROM h_pasos x WHERE x.paso_clave = n.paso_clave)
                                                               THEN 'paso_no_pertenece_al_programa'
         WHEN p.paso IS NULL                                   THEN 'paso_no_reconocido'
         WHEN NOT p.es_alta AND p.paso_codigo IS NULL          THEN 'paso_sin_equivalente_en_catalogo'
         WHEN n.fecha_vacia                                    THEN 'fecha_vacia'
         WHEN n.fecha IS NULL                                  THEN 'fecha_ilegible_o_imposible'
         WHEN n.fecha NOT BETWEEN date '2015-01-01' AND date '2035-12-31'
                                                               THEN 'fecha_fuera_de_rango'
       END AS motivo
FROM h_norm n
LEFT JOIN h_programa_profe pp ON pp.profe = n.profe
LEFT JOIN h_pasos p           ON p.programa = n.programa AND p.paso_clave = n.paso_clave;

-- ---------------------------------------------------------------------------
-- 4. Duplicados (mismo profe + mismo paso) entre las filas que siguen vivas
--    Se queda: mejor fiabilidad, luego fecha más antigua, luego primera del fichero.
-- ---------------------------------------------------------------------------
CREATE TEMP TABLE h_dup AS
SELECT raw_id,
       row_number() OVER w AS rn,
       first_value(fecha) OVER w AS fecha_ganadora,
       fecha
FROM h_motivo
WHERE motivo IS NULL
WINDOW w AS (PARTITION BY profe, paso
             ORDER BY CASE fiabilidad WHEN 'alta' THEN 1 WHEN 'media' THEN 2 ELSE 3 END,
                      fecha, raw_id);

CREATE TEMP TABLE historico_descartes AS
SELECT m.raw_id,
       coalesce(m.motivo,
                CASE WHEN d.fecha = d.fecha_ganadora THEN 'duplicado_exacto'
                     ELSE 'duplicado_con_fecha_distinta' END) AS motivo
FROM h_motivo m
LEFT JOIN h_dup d ON d.raw_id = m.raw_id AND d.rn > 1
WHERE m.motivo IS NOT NULL OR d.raw_id IS NOT NULL;

-- ---------------------------------------------------------------------------
-- 5. Filas buenas + alta de cada profe + marcas
-- ---------------------------------------------------------------------------
CREATE TEMP TABLE h_buenas AS
SELECT m.* FROM h_motivo m
WHERE NOT EXISTS (SELECT 1 FROM historico_descartes d WHERE d.raw_id = m.raw_id);

-- profe.fecha_alta: la fila «Empieza con nosotras»; si no hay, el `inicio` del fichero.
CREATE TEMP TABLE h_inicio AS
SELECT profe, programa,
       coalesce(min(fecha) FILTER (WHERE es_alta), min(inicio)) AS fecha_alta
FROM h_buenas GROUP BY profe, programa;

-- Sin ninguna fecha de alta no se puede crear la profe (profe.fecha_alta es NOT NULL).
INSERT INTO historico_descartes
SELECT b.raw_id, 'profe_sin_fecha_de_alta'
FROM h_buenas b JOIN h_inicio i USING (profe) WHERE i.fecha_alta IS NULL;

CREATE TEMP TABLE h_final AS
SELECT b.raw_id, b.profe, b.programa, b.paso, b.orden, b.es_alta, b.paso_codigo, b.fecha,
       coalesce(b.fiabilidad, 'baja')                       AS fiabilidad,   -- vacía o rara => la más prudente
       coalesce(b.fiabilidad, 'baja') <> 'alta'             AS fecha_aproximada,
       b.fiabilidad_rara,
       nullif(concat_ws(',',
           CASE WHEN b.fecha < i.fecha_alta THEN 'fecha_antes_de_inicio' END,
           CASE WHEN EXISTS (SELECT 1 FROM h_buenas o
                             WHERE o.profe = b.profe AND o.orden < b.orden AND o.fecha > b.fecha)
                THEN 'paso_fuera_de_orden' END), '')         AS anomalia
FROM h_buenas b
JOIN h_inicio i USING (profe)
WHERE i.fecha_alta IS NOT NULL;

-- ---------------------------------------------------------------------------
-- 6. CARGA EN profe / evento_paso
--    fecha_registro se queda en su valor por defecto (ahora): es cuándo se apunta, no cuándo pasó.
-- ---------------------------------------------------------------------------
WITH ins AS (
    INSERT INTO profe (codigo, programa_id, fecha_alta, estado)          -- decisión F
    SELECT i.profe, g.id, i.fecha_alta, 'finalizada'
    FROM h_inicio i JOIN programa g ON g.codigo = i.programa
    WHERE i.fecha_alta IS NOT NULL
    ON CONFLICT (codigo) DO NOTHING
    RETURNING 1
)
SELECT count(*) AS profes_nuevas FROM ins \gset

WITH ins AS (
    INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, fecha_aproximada, origen, nota)
    SELECT pr.id, pa.id, 'hecho', f.fecha, f.fecha_aproximada, 'importacion',
           concat_ws('; ', 'histórico',
                     CASE WHEN f.fiabilidad <> 'alta' THEN 'fiabilidad=' || f.fiabilidad END,
                     f.anomalia)
    FROM h_final f
    JOIN profe    pr ON pr.codigo = f.profe
    JOIN programa g  ON g.codigo = f.programa
    JOIN paso     pa ON pa.programa_id = g.id AND pa.codigo = f.paso_codigo
    WHERE NOT f.es_alta
      AND NOT EXISTS (SELECT 1 FROM evento_paso e                         -- repetible sin duplicar
                      WHERE e.profe_id = pr.id AND e.paso_id = pa.id AND e.origen = 'importacion')
    RETURNING 1
)
SELECT count(*) AS eventos_nuevos FROM ins \gset

-- ---------------------------------------------------------------------------
-- 7. Percentiles de cada paso
-- ---------------------------------------------------------------------------
REFRESH MATERIALIZED VIEW mv_referencia_paso;

-- ---------------------------------------------------------------------------
-- 8. Resumen de calidad
-- ---------------------------------------------------------------------------
\echo
\echo '=== RESUMEN DE CALIDAD DEL HISTÓRICO ==='
SELECT concepto, filas FROM (
    SELECT 10 AS o, 'Filas cargadas en historico_raw'                       AS concepto, count(*) AS filas FROM historico_raw
    UNION ALL SELECT 20, 'Filas descartadas (total)',                               count(*) FROM historico_descartes
    UNION ALL SELECT 30, '   descartadas: ' || motivo,                              count(*) FROM historico_descartes GROUP BY motivo
    UNION ALL SELECT 40, 'Filas limpias',                                           count(*) FROM h_final
    UNION ALL SELECT 42, '   «Empieza con nosotras» (van a profe.fecha_alta)',      count(*) FROM h_final WHERE es_alta
    UNION ALL SELECT 44, '   eventos (van a evento_paso)',                          count(*) FROM h_final WHERE NOT es_alta
    UNION ALL SELECT 50, 'Profes nuevas creadas',                                   :profes_nuevas
    UNION ALL SELECT 52, 'Eventos nuevos insertados en evento_paso',                :eventos_nuevos
    UNION ALL SELECT 60, '   con fecha aproximada (fiabilidad media)',              count(*) FROM h_final WHERE NOT es_alta AND fiabilidad = 'media'
    UNION ALL SELECT 70, '   con fecha dudosa (fiabilidad baja)',                   count(*) FROM h_final WHERE NOT es_alta AND fiabilidad = 'baja'
    UNION ALL SELECT 75, '   con fiabilidad vacía o desconocida (tratada como baja)', count(*) FROM h_final WHERE NOT es_alta AND fiabilidad_rara
    UNION ALL SELECT 80, '   marcados paso_fuera_de_orden',                         count(*) FROM h_final WHERE NOT es_alta AND anomalia LIKE '%paso_fuera_de_orden%'
    UNION ALL SELECT 90, '   marcados fecha_antes_de_inicio',                       count(*) FROM h_final WHERE NOT es_alta AND anomalia LIKE '%fecha_antes_de_inicio%'
    UNION ALL SELECT 100, 'Profes distintas en historico_raw',                      count(DISTINCT profe) FROM h_norm WHERE profe IS NOT NULL
    UNION ALL SELECT 110, 'Profes con al menos una fila limpia',                    count(DISTINCT profe) FROM h_final
) t ORDER BY o, concepto;

\echo
\echo '=== mv_referencia_paso (días que tarda cada paso) ==='
SELECT g.codigo AS programa, p.orden, p.codigo AS paso, r.n,
       round(r.p25::numeric, 1) AS p25, round(r.p50::numeric, 1) AS p50,
       round(r.p75::numeric, 1) AS p75, round(r.p90::numeric, 1) AS p90
FROM mv_referencia_paso r
JOIN paso p ON p.id = r.paso_id
JOIN programa g ON g.id = p.programa_id
ORDER BY g.codigo, p.orden;

COMMIT;
