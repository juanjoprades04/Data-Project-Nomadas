-- Recorridos según la presentación de Profes Nómadas (v0, a confirmar con
-- la lista oficial de pasos que nos van a pasar). Perfiles 100% inventados.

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
