-- Recorridos según la presentación de Profes Nómadas (v0, a confirmar con
-- la lista oficial de pasos que nos van a pasar). Perfiles 100% inventados:
-- P0417 + 18 profes generadas en pasos distintos (ver final del fichero).

INSERT INTO pais (codigo, nombre) VALUES ('IE', 'Irlanda');

INSERT INTO programa (codigo, nombre) VALUES
  ('creche', 'Crèche'), ('primaria', 'Primaria'), ('secundaria', 'Secundaria');

-- Crèche: primero el trabajo, luego los papeles
INSERT INTO paso (programa_id, codigo, nombre, orden, responsable, depende_de_externo)
SELECT id, v.codigo, v.nombre, v.orden, v.resp::responsable_paso, v.ext
FROM programa, (VALUES
  ('punto_partida', 'Punto de partida',  1, 'profe',          NULL),
  ('cv_carta',      'CV y carta',        2, 'profe_y_equipo', NULL),
  ('busqueda',      'Búsqueda',          3, 'externo',        'crèches'),
  ('oferta_papeles','Oferta y papeles',  4, 'profe_y_equipo', NULL),
  ('mudanza',       'Mudanza',           5, 'profe_y_equipo', NULL),
  ('llegada',       'Llegada',           6, 'externo',        'administración')
) AS v(codigo, nombre, orden, resp, ext)
WHERE programa.codigo = 'creche';

-- Primaria y secundaria: primero el registro, luego el trabajo
INSERT INTO paso (programa_id, codigo, nombre, orden, responsable, depende_de_externo)
SELECT pg.id, v.codigo, v.nombre, v.orden, v.resp::responsable_paso, v.ext
FROM programa pg, (VALUES
  ('papeles',       'Papeles',           1, 'externo',        'universidad, Ministerio'),
  ('solicitud_tc',  'Solicitud Teaching Council', 2, 'profe_y_equipo', NULL),
  ('espera_numero', 'Espera y número',   3, 'externo',        'Teaching Council'),
  ('cv_formulario', 'CV y formulario',   4, 'profe_y_equipo', NULL),
  ('busqueda',      'Búsqueda',          5, 'externo',        'centros'),
  ('mudanza_alta',  'Mudanza y alta',    6, 'externo',        'administración')
) AS v(codigo, nombre, orden, resp, ext)
WHERE pg.codigo IN ('primaria', 'secundaria');

-- Dependencias por defecto: cada paso requiere el anterior...
INSERT INTO paso_dependencia (paso_id, requiere_paso_id)
SELECT p.id, prev.id
FROM paso p JOIN paso prev
  ON prev.programa_id = p.programa_id AND prev.orden = p.orden - 1;

-- ...excepto donde se puede ir en paralelo: el CV de primaria/secundaria
-- se puede preparar mientras se espera al Teaching Council.
DELETE FROM paso_dependencia d
USING paso p, paso prev
WHERE d.paso_id = p.id AND d.requiere_paso_id = prev.id
  AND p.codigo = 'cv_formulario' AND prev.codigo = 'espera_numero';
INSERT INTO paso_dependencia (paso_id, requiere_paso_id)
SELECT p.id, req.id FROM paso p JOIN paso req ON req.programa_id = p.programa_id
WHERE p.codigo = 'cv_formulario' AND req.codigo = 'papeles';

-- Documentos que bloquean "Solicitud Teaching Council"
INSERT INTO tipo_documento (codigo, nombre, caduca_en_dias) VALUES
  ('titulo', 'Título universitario', NULL),
  ('notas', 'Certificado de notas', NULL),
  ('guias_docentes', 'Guías docentes traducidas (traductora jurada)', NULL),
  ('c1_ingles', 'Certificado oficial C1 de inglés', NULL),
  ('garda_vetting', 'Garda Vetting', 30);

INSERT INTO paso_documento_requerido (paso_id, tipo_documento_id)
SELECT p.id, t.id FROM paso p, tipo_documento t
WHERE p.codigo = 'papeles' AND t.codigo IN ('titulo','notas','guias_docentes','c1_ingles');

-- Equipo y perfiles inventados
INSERT INTO miembro_equipo (nombre, email, rol) VALUES
  ('Orientadora Demo', 'orientadora@example.com', 'orientadora');

INSERT INTO profe (codigo, programa_id, fecha_alta, orientadora_id)
SELECT 'P0417', id, CURRENT_DATE - 120, (SELECT id FROM miembro_equipo LIMIT 1)
FROM programa WHERE codigo = 'primaria';

INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, origen)
SELECT pr.id, p.id, 'hecho', CURRENT_DATE - 60, 'profe'
FROM profe pr JOIN paso p ON p.programa_id = pr.programa_id AND p.codigo = 'papeles'
WHERE pr.codigo = 'P0417';

-- >>> profes generadas (scripts/generar_seed_profes.py, no editar a mano)
INSERT INTO profe (codigo, programa_id, fecha_alta, estado, orientadora_id)
SELECT v.codigo, pg.id, CURRENT_DATE - v.hace, v.estado::estado_profe,
       (SELECT id FROM miembro_equipo LIMIT 1)
FROM (VALUES
  ('P0001', 'creche', 5, 'activa'),
  ('P0002', 'creche', 30, 'activa'),
  ('P0003', 'creche', 24, 'activa'),
  ('P0004', 'creche', 92, 'activa'),
  ('P0005', 'creche', 61, 'activa'),
  ('P0006', 'creche', 52, 'activa'),
  ('P0007', 'creche', 77, 'activa'),
  ('P0008', 'creche', 156, 'activa'),
  ('P0009', 'creche', 157, 'activa'),
  ('P0010', 'creche', 146, 'finalizada'),
  ('P0011', 'creche', 180, 'finalizada'),
  ('P0013', 'primaria', 181, 'activa'),
  ('P0014', 'primaria', 76, 'activa'),
  ('P0015', 'primaria', 22, 'activa'),
  ('P0016', 'primaria', 155, 'activa'),
  ('P0017', 'primaria', 224, 'finalizada'),
  ('P0019', 'secundaria', 3, 'activa'),
  ('P0020', 'secundaria', 125, 'activa')
) AS v(codigo, programa, hace, estado)
JOIN programa pg ON pg.codigo = v.programa;

INSERT INTO privado.profe_datos_personales (profe_id, nombre, email)
SELECT pr.id, v.nombre, v.email
FROM (VALUES
  ('P0001', 'Laura Pérez', 'laura.perez@example.com'),
  ('P0002', 'Ana Ruiz', 'ana.ruiz@example.com'),
  ('P0003', 'Nuria Ferrer', 'nuria.ferrer@example.com'),
  ('P0004', 'Irene García', 'irene.garcia@example.com'),
  ('P0005', 'Lucía Martín', 'lucia.martin@example.com'),
  ('P0006', 'Carla Sanz', 'carla.sanz@example.com'),
  ('P0007', 'Elena Vila', 'elena.vila@example.com'),
  ('P0008', 'Sara López', 'sara.lopez@example.com'),
  ('P0009', 'Marina Torres', 'marina.torres@example.com'),
  ('P0010', 'Rocío Blanco', 'rocio.blanco@example.com'),
  ('P0011', 'Alba Díaz', 'alba.diaz@example.com'),
  ('P0013', 'Pablo Moreno', 'pablo.moreno@example.com'),
  ('P0014', 'Clara Jiménez', 'clara.jimenez@example.com'),
  ('P0015', 'Andrea Navarro', 'andrea.navarro@example.com'),
  ('P0016', 'Teresa Quintana', 'teresa.quintana@example.com'),
  ('P0017', 'Mario Esteve', 'mario.esteve@example.com'),
  ('P0019', 'Inés Herrero', 'ines.herrero@example.com'),
  ('P0020', 'Jorge Martí', 'jorge.marti@example.com')
) AS v(codigo, nombre, email)
JOIN profe pr ON pr.codigo = v.codigo;

INSERT INTO profe_asignatura (profe_id, asignatura)
SELECT pr.id, v.asignatura FROM (VALUES
  ('P0019', 'Inglés'),
  ('P0020', 'Matemáticas'),
  ('P0020', 'Física')
) AS v(codigo, asignatura)
JOIN profe pr ON pr.codigo = v.codigo;

-- fecha_registro = un día después de fecha_real (se apunta al día siguiente)
INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, fecha_registro, origen)
SELECT pr.id, p.id, v.estado::estado_paso, CURRENT_DATE - v.hace,
       (CURRENT_DATE - v.hace + 1)::timestamptz, 'equipo'
FROM (VALUES
  ('P0001', 'punto_partida', 'en_curso', 5),
  ('P0002', 'punto_partida', 'en_curso', 30),
  ('P0003', 'punto_partida', 'hecho', 12),
  ('P0003', 'cv_carta', 'en_curso', 12),
  ('P0004', 'punto_partida', 'hecho', 78),
  ('P0004', 'cv_carta', 'en_curso', 78),
  ('P0005', 'punto_partida', 'hecho', 53),
  ('P0005', 'cv_carta', 'hecho', 9),
  ('P0005', 'busqueda', 'en_curso', 9),
  ('P0006', 'punto_partida', 'hecho', 32),
  ('P0006', 'cv_carta', 'hecho', 4),
  ('P0006', 'busqueda', 'en_curso', 4),
  ('P0007', 'punto_partida', 'hecho', 70),
  ('P0007', 'cv_carta', 'hecho', 47),
  ('P0007', 'busqueda', 'hecho', 40),
  ('P0007', 'oferta_papeles', 'en_curso', 40),
  ('P0008', 'punto_partida', 'hecho', 139),
  ('P0008', 'cv_carta', 'hecho', 85),
  ('P0008', 'busqueda', 'hecho', 69),
  ('P0008', 'oferta_papeles', 'hecho', 58),
  ('P0008', 'mudanza', 'en_curso', 58),
  ('P0009', 'punto_partida', 'hecho', 145),
  ('P0009', 'cv_carta', 'hecho', 93),
  ('P0009', 'busqueda', 'hecho', 69),
  ('P0009', 'oferta_papeles', 'hecho', 48),
  ('P0009', 'mudanza', 'hecho', 10),
  ('P0009', 'llegada', 'en_curso', 10),
  ('P0010', 'punto_partida', 'hecho', 136),
  ('P0010', 'cv_carta', 'hecho', 111),
  ('P0010', 'busqueda', 'hecho', 96),
  ('P0010', 'oferta_papeles', 'hecho', 80),
  ('P0010', 'mudanza', 'hecho', 50),
  ('P0010', 'llegada', 'hecho', 20),
  ('P0011', 'punto_partida', 'hecho', 167),
  ('P0011', 'cv_carta', 'hecho', 131),
  ('P0011', 'busqueda', 'hecho', 118),
  ('P0011', 'oferta_papeles', 'hecho', 103),
  ('P0011', 'mudanza', 'hecho', 64),
  ('P0011', 'llegada', 'hecho', 45),
  ('P0013', 'papeles', 'hecho', 141),
  ('P0013', 'solicitud_tc', 'hecho', 131),
  ('P0013', 'espera_numero', 'en_curso', 131),
  ('P0014', 'papeles', 'hecho', 54),
  ('P0014', 'solicitud_tc', 'hecho', 40),
  ('P0014', 'espera_numero', 'en_curso', 40),
  ('P0015', 'papeles', 'en_curso', 22),
  ('P0016', 'papeles', 'hecho', 125),
  ('P0016', 'solicitud_tc', 'hecho', 110),
  ('P0016', 'espera_numero', 'hecho', 27),
  ('P0016', 'cv_formulario', 'hecho', 15),
  ('P0016', 'busqueda', 'en_curso', 15),
  ('P0017', 'papeles', 'hecho', 199),
  ('P0017', 'solicitud_tc', 'hecho', 191),
  ('P0017', 'espera_numero', 'hecho', 102),
  ('P0017', 'cv_formulario', 'hecho', 89),
  ('P0017', 'busqueda', 'hecho', 77),
  ('P0017', 'mudanza_alta', 'hecho', 30),
  ('P0019', 'papeles', 'en_curso', 3),
  ('P0020', 'papeles', 'hecho', 79),
  ('P0020', 'solicitud_tc', 'hecho', 70),
  ('P0020', 'espera_numero', 'en_curso', 70)
) AS v(codigo, paso, estado, hace)
JOIN profe pr ON pr.codigo = v.codigo
JOIN paso p   ON p.programa_id = pr.programa_id AND p.codigo = v.paso;

-- Ejemplo de corrección (R1): a Lucía (P0005) le marcaron 'busqueda' como hecha
-- por error. No se edita: se añade un evento nuevo que la devuelve a en_curso.
INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, fecha_registro, origen, nota)
SELECT pr.id, p.id, v.estado::estado_paso, CURRENT_DATE - 2, now() - v.antes, 'equipo', v.nota
FROM (VALUES
  ('hecho',    interval '1 day', 'Apuntado por error'),
  ('en_curso', interval '0',     'Corrige el error de ayer: aún no tiene oferta')
) AS v(estado, antes, nota)
JOIN profe pr ON pr.codigo = 'P0005'
JOIN paso p   ON p.programa_id = pr.programa_id AND p.codigo = 'busqueda';
-- <<< profes generadas

-- Primera administradora: sin ella nadie podría entrar a dar de alta al resto del
-- equipo. Va al final para que las profes de arriba sigan teniendo como orientadora
-- a 'Orientadora Demo'. En la nube, la primera administradora se crea al desplegar.
INSERT INTO miembro_equipo (nombre, email, rol) VALUES
  ('Administradora Demo', 'admin@example.com', 'admin');
