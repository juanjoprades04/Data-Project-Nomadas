-- Solo para el esquema de ensayo, dentro de BEGIN ... ROLLBACK.
DO $$
BEGIN
    IF current_schema <> 'pn_ensayo' OR current_schema IS NULL THEN
        RAISE EXCEPTION 'Usar un esquema aislado pn_ensayo';
    END IF;
END $$;
SET LOCAL gestion.fecha_referencia = '2030-04-30';

-- Dos pasos paralelos tras Papeles. 5 pares observados por paso.
INSERT INTO profe(codigo, programa_id, fecha_alta, estado)
SELECT v.codigo, pg.id, DATE '2030-01-01', v.estado::estado_profe
FROM programa pg CROSS JOIN (VALUES
    ('REF1','finalizada'),('REF2','finalizada'),('REF3','finalizada'),
    ('REF4','finalizada'),('REF5','finalizada'),
    ('P75','activa'),('P90','activa'),('PAR','activa'),('DOBLE','activa'),
    ('NULA','activa'),('APROX','activa'),('CORR','activa'),('TARDE','activa'),
    ('PAUSA','pausada'),('BAJA','abandono'),('FIN','finalizada'),
    ('VACIA','activa'),('OMITE','activa'),('DUP','activa'),('SINREF','activa')
) AS v(codigo,estado) WHERE pg.codigo = 'primaria';

INSERT INTO evento_paso(profe_id,paso_id,estado,fecha_real,fecha_registro,origen)
SELECT pr.id,p.id,'hecho',DATE '2030-01-10',TIMESTAMPTZ '2030-01-11 12:00+00','equipo'
FROM profe pr JOIN paso p ON p.programa_id = pr.programa_id
WHERE pr.fecha_alta = DATE '2030-01-01' AND pr.codigo <> 'VACIA' AND p.codigo = 'papeles';

INSERT INTO evento_paso(profe_id,paso_id,estado,fecha_real,fecha_registro,origen)
SELECT pr.id,p.id,x.estado::estado_paso,DATE '2030-02-01' + x.dia,
       TIMESTAMPTZ '2030-02-02 12:00+00' + x.dia * interval '1 day','equipo'
FROM (VALUES ('REF1',2),('REF2',4),('REF3',6),('REF4',10),('REF5',20)) AS f(codigo,dias)
JOIN profe pr ON pr.codigo = f.codigo
JOIN paso p ON p.programa_id = pr.programa_id AND p.codigo IN ('solicitud_tc','cv_formulario')
CROSS JOIN LATERAL (VALUES ('en_curso',0),('hecho',f.dias)) AS x(estado,dia);

-- El orden lo fija fecha_registro. DUP repite el mismo inicio.
INSERT INTO evento_paso(profe_id,paso_id,estado,fecha_real,fecha_registro,fecha_aproximada,origen)
SELECT pr.id,p.id,f.estado::estado_paso,DATE '2030-04-30' - f.dias,
       TIMESTAMPTZ '2030-04-30 10:00+00' + f.orden * interval '1 minute',
       f.codigo = 'APROX','equipo'
FROM (VALUES
    ('P75','solicitud_tc','en_curso',10,1),
    ('P90','solicitud_tc','en_curso',16,1),
    ('PAR','solicitud_tc','en_curso',17,1),
    ('DOBLE','solicitud_tc','en_curso',18,1),
    ('DOBLE','cv_formulario','en_curso',3,2),
    ('NULA','solicitud_tc','en_curso',NULL,1),
    ('APROX','solicitud_tc','en_curso',50,1),
    ('CORR','solicitud_tc','en_curso',20,1),
    ('CORR','solicitud_tc','hecho',5,2),
    ('CORR','solicitud_tc','en_curso',4,3),
    ('TARDE','solicitud_tc','hecho',10,1),
    ('TARDE','solicitud_tc','en_curso',20,2),
    ('PAUSA','solicitud_tc','en_curso',30,1),
    ('BAJA','solicitud_tc','en_curso',30,1),
    ('FIN','solicitud_tc','en_curso',30,1),
    ('OMITE','solicitud_tc','no_aplica',12,1),
    ('DUP','solicitud_tc','en_curso',12,1),
    ('DUP','solicitud_tc','en_curso',12,2),
    ('SINREF','solicitud_tc','hecho',8,1),
    ('SINREF','espera_numero','en_curso',7,2)
) AS f(codigo,paso,estado,dias,orden)
JOIN profe pr ON pr.codigo=f.codigo
JOIN paso p ON p.programa_id=pr.programa_id AND p.codigo=f.paso;

INSERT INTO documento(profe_id,tipo_documento_id,paso_id,gcs_uri,nombre_archivo,
                      mime_type,tamano_bytes,estado,created_at)
SELECT pr.id,t.id,p.id,'gs://demo/' || f.n,'demo.pdf','application/pdf',1,
       f.estado::estado_documento,TIMESTAMPTZ '2030-01-01 10:00+00' + f.n * interval '1 day'
FROM (VALUES ('titulo','rechazado',1),('titulo','aprobado',2),('notas','en_revision',3))
     AS f(tipo,estado,n)
JOIN tipo_documento t ON t.codigo=f.tipo
JOIN profe pr ON pr.codigo='VACIA'
JOIN paso p ON p.programa_id=pr.programa_id AND p.codigo='papeles';
REFRESH MATERIALIZED VIEW mv_referencia_paso;
