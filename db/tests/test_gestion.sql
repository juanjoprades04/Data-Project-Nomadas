-- psql -X -v ON_ERROR_STOP=1 -f db/tests/test_gestion.sql
-- Se necesita el propietario local de la demo con permiso de crear roles.
\set ON_ERROR_STOP on
BEGIN;
CREATE SCHEMA pn_ensayo;
SET LOCAL search_path TO pn_ensayo;
\ir ../schema.sql
\ir ../seed.sql
\ir ../views/gestion.sql
REFRESH MATERIALIZED VIEW mv_referencia_paso;

CREATE FUNCTION comprobar(ok boolean, caso text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF ok IS DISTINCT FROM true THEN RAISE EXCEPTION 'FALLO %', caso; END IF;
    RAISE NOTICE 'OK %', caso;
END $$;

SELECT comprobar((SELECT cardinality(disponibles) = 2 AND bloqueados = 3
                         AND completados = 1 AND en_curso = 0 AND ritmo = 'SIN_DATOS'
                  FROM v_gestion_progreso WHERE codigo = 'P0417'), 'seed y paralelismo');
SELECT comprobar((SELECT n = 0 AND n_hitos = 1 AND p50_hitos = 60 AND p50 IS NULL
                  FROM v_gestion_referencias WHERE programa = 'Primaria' AND paso = 'Papeles'),
                 'intervalo de alta a hito separado de la duración');

\ir fixtures_gestion.sql
SELECT comprobar((SELECT n = 5 AND media = 8.4 AND p25 = 4 AND p50 = 6 AND p75 = 10 AND p90 = 16
                  FROM v_gestion_referencias WHERE programa='Primaria' AND paso='Solicitud Teaching Council'),
                 'percentiles de pares explícitos');
SELECT comprobar(g.ritmo = f.esperado, f.codigo || ' ' || f.esperado)
FROM (VALUES ('P75','NORMAL'),('P90','LENTO'),('PAR','PARADO'),('DOBLE','PARADO'),
             ('SINREF','SIN_DATOS'),('VACIA','SIN_DATOS'),('APROX','SIN_DATOS'),
             ('NULA','SIN_DATOS'),('DUP','LENTO'),('CORR','SIN_DATOS'),('TARDE','SIN_DATOS'))
     AS f(codigo,esperado)
LEFT JOIN v_gestion_progreso g USING (codigo);

SELECT comprobar((SELECT count(*) = 2 AND min(dias_transcurridos)=3 AND max(dias_transcurridos)=18
                  FROM v_gestion_ritmo WHERE codigo='DOBLE' AND ritmo IS NOT NULL),
                 'dos relojes independientes');
SELECT comprobar((SELECT estado='en_curso' AND calidad=f.calidad AND dias_transcurridos IS NULL
                  FROM v_gestion_pasos WHERE codigo=f.codigo AND paso='Solicitud Teaching Council'),
                 'calidad ' || f.codigo)
FROM (VALUES ('CORR','revisar_inicio'),('TARDE','fuera_de_orden'),
             ('NULA','sin_fecha'),('APROX','aproximada')) AS f(codigo,calidad);
SELECT comprobar((SELECT no_aplicables=1 AND aplicables=5 AND porcentaje_aplicables=20
                         AND 'Espera y número'=ANY(disponibles)
                  FROM v_gestion_progreso WHERE codigo='OMITE'), 'no aplicable libera dependencia');
SELECT comprobar((SELECT count(*)=3 AND bool_and(ritmo IS NULL)
                  FROM v_gestion_progreso WHERE codigo IN ('BAJA','PAUSA','FIN')),
                 'estados administrativos excluidos');
SELECT comprobar((SELECT cardinality(documentos_pendientes)=3
                         AND 'notas (en_revision)'=ANY(documentos_pendientes)
                         AND NOT ('titulo (rechazado)'=ANY(documentos_pendientes))
                  FROM v_gestion_acciones WHERE codigo='VACIA' AND paso='Papeles'),
                 'último documento y requisitos ausentes');
SELECT comprobar((SELECT n=5 AND evaluables=5 AND retrasados=4 AND porcentaje_retrasados=80
                  FROM v_gestion_cuellos_botella WHERE programa='Primaria' AND paso='Solicitud Teaching Council'),
                 'denominador solo evaluables');
SELECT comprobar((SELECT expedientes_bloqueados=1 FROM v_gestion_cuellos_botella
                  WHERE programa='Primaria' AND paso='Papeles'), 'un expediente con dos dependencias');
SELECT comprobar((SELECT profesores=21 AND expedientes_activos=13 AND pausados=1 AND abandonados=1
                         AND finalizados=6 AND normales=1 AND lentos=2 AND parados=2 AND sin_datos=8
                  FROM v_gestion_resumen), 'sin duplicar profesores');
SELECT comprobar((SELECT count(*)=4 FROM v_gestion_alertas), 'alertas individuales');

-- Una consulta agregada autorizada y otra directa a la tabla personal denegada.
CREATE ROLE pn_ensayo_lector NOLOGIN;
GRANT USAGE ON SCHEMA pn_ensayo TO pn_ensayo_lector;
GRANT SELECT ON v_gestion_progreso TO pn_ensayo_lector;
SET LOCAL ROLE pn_ensayo_lector;
DO $$
BEGIN
    PERFORM codigo FROM v_gestion_progreso;
    BEGIN
        PERFORM nombre FROM profe_datos_personales;
        RAISE EXCEPTION 'FALLO acceso personal permitido';
    EXCEPTION WHEN insufficient_privilege THEN
        RAISE NOTICE 'OK acceso personal denegado';
    END;
END $$;
RESET ROLE;

SAVEPOINT cierre_paralelo;
INSERT INTO evento_paso(profe_id,paso_id,estado,fecha_real,fecha_registro,origen)
SELECT pr.id,p.id,'hecho',DATE '2030-04-30',TIMESTAMPTZ '2030-04-30 14:00+00','equipo'
FROM profe pr JOIN paso p ON pr.programa_id=p.programa_id
WHERE pr.codigo='DOBLE' AND p.codigo='cv_formulario';
SELECT comprobar((SELECT dias_transcurridos=18 AND ritmo='PARADO'
                  FROM v_gestion_ritmo WHERE codigo='DOBLE' AND paso='Solicitud Teaching Council'),
                 'cerrar el CV no reinicia el reloj del otro paso');
SELECT comprobar((SELECT duracion_dias=3 AND fecha_inicio=DATE '2030-04-27'
                  FROM v_gestion_pasos WHERE codigo='DOBLE' AND paso='CV y formulario'),
                 'duración independiente de otros hitos');
ROLLBACK TO cierre_paralelo;

-- No hay clave para dos expedientes de la misma persona en el esquema inicial.
DO $$
BEGIN
    INSERT INTO profe(codigo,programa_id,fecha_alta)
    SELECT codigo,programa_id,DATE '2030-03-01' FROM profe WHERE codigo='DOBLE';
    RAISE EXCEPTION 'Revisar el soporte de procesos múltiples';
EXCEPTION WHEN unique_violation THEN
    RAISE NOTICE 'LIMITACIÓN confirmada: código único, sin entidad proceso';
END $$;

-- Solo una marca ficticia de importación en esta transacción.
INSERT INTO evento_paso(profe_id,paso_id,estado,fecha_real,origen)
SELECT pr.id,p.id,'hecho',DATE '2030-04-15','importacion'
FROM profe pr JOIN paso p ON pr.programa_id=p.programa_id
WHERE pr.codigo='VACIA' AND p.codigo='papeles';
SELECT comprobar((SELECT bool_and(fuente='mixta' AND n=0 AND n_hitos IS NULL AND p90 IS NULL)
                  FROM v_gestion_referencias) AND NOT EXISTS(SELECT FROM v_gestion_resumen),
                 'no publicar agregados de orígenes mezclados');
ROLLBACK;
