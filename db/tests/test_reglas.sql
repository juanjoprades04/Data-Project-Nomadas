-- =====================================================================
-- db/tests/test_reglas.sql · Comprueba las reglas R1, R2 y R3 del esquema.
-- Se lanza DESPUÉS de schema.sql y seed.sql:
--   psql -v ON_ERROR_STOP=1 -f db/tests/test_reglas.sql
-- Si una regla no se cumple, el script acaba con ERROR "FALLO ..." y la CI
-- se pone en rojo. Todo va dentro de una transacción que se deshace al final.
-- =====================================================================
BEGIN;

-- R1 · evento_paso no admite UPDATE, DELETE ni TRUNCATE ----------------
DO $$
BEGIN
  BEGIN
    UPDATE evento_paso SET nota = 'cambiado' WHERE id = (SELECT min(id) FROM evento_paso);
    RAISE EXCEPTION 'FALLO R1: se ha podido hacer UPDATE en evento_paso';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM LIKE 'FALLO%' THEN RAISE; END IF;
  END;
  BEGIN
    DELETE FROM evento_paso WHERE id = (SELECT min(id) FROM evento_paso);
    RAISE EXCEPTION 'FALLO R1: se ha podido hacer DELETE en evento_paso';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM LIKE 'FALLO%' THEN RAISE; END IF;
  END;
  BEGIN
    TRUNCATE evento_paso;
    RAISE EXCEPTION 'FALLO R1: se ha podido hacer TRUNCATE en evento_paso';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM LIKE 'FALLO%' THEN RAISE; END IF;
  END;
  BEGIN
    DELETE FROM profe WHERE codigo = 'P0001';  -- tiene eventos: no se puede borrar
    RAISE EXCEPTION 'FALLO R1: borrar una profe ha borrado sus eventos';
  EXCEPTION WHEN foreign_key_violation THEN NULL;
  END;
  RAISE NOTICE 'OK R1: evento_paso es de solo inserción';
END $$;

-- R1 · la API sí puede insertar eventos, pero no modificarlos
SET LOCAL ROLE pn_app;
INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, origen, nota)
SELECT pr.id, p.id, 'en_curso', CURRENT_DATE, 'sistema', 'test'
FROM profe pr JOIN paso p ON p.programa_id = pr.programa_id
WHERE pr.codigo = 'P0001' AND p.orden = 1;
DO $$
BEGIN
  UPDATE evento_paso SET nota = 'x' WHERE nota = 'test';
  RAISE EXCEPTION 'FALLO R1: pn_app puede hacer UPDATE';
EXCEPTION WHEN insufficient_privilege THEN
  RAISE NOTICE 'OK R1: pn_app inserta eventos pero no tiene permiso de UPDATE';
END $$;
RESET ROLE;

-- R2 · datos personales sólo con permiso --------------------------------
SET LOCAL ROLE pn_analista;
DO $$
BEGIN
  PERFORM 1 FROM privado.profe_datos_personales LIMIT 1;
  RAISE EXCEPTION 'FALLO R2: pn_analista puede leer datos personales';
EXCEPTION WHEN insufficient_privilege THEN
  RAISE NOTICE 'OK R2: pn_analista no puede leer datos personales';
END $$;
RESET ROLE;

SET LOCAL ROLE pn_app;
DO $$
BEGIN
  PERFORM 1 FROM privado.profe_datos_personales LIMIT 1;
  RAISE EXCEPTION 'FALLO R2: pn_app puede leer datos personales';
EXCEPTION WHEN insufficient_privilege THEN
  RAISE NOTICE 'OK R2: pn_app no puede leer datos personales';
END $$;
RESET ROLE;

SET LOCAL ROLE pn_app;
DO $$
BEGIN
  PERFORM 1 FROM privado.acceso LIMIT 1;
  RAISE EXCEPTION 'FALLO R2: pn_app puede leer las contraseñas';
EXCEPTION WHEN insufficient_privilege THEN
  RAISE NOTICE 'OK R2: pn_app no puede leer las contraseñas';
END $$;
RESET ROLE;

SET LOCAL ROLE pn_datos_personales;
DO $$
DECLARE n int;
BEGIN
  SELECT count(*) INTO n FROM privado.profe_datos_personales;
  RAISE NOTICE 'OK R2: pn_datos_personales sí puede leerlos (% filas)', n;
END $$;
RESET ROLE;

-- R3 · sin dependencias en círculo ---------------------------------------
DO $$
DECLARE v_primero int; v_ultimo int; v_otro_programa int;
BEGIN
  SELECT p.id INTO v_primero FROM paso p JOIN programa pg ON pg.id = p.programa_id
   WHERE pg.codigo = 'creche' ORDER BY p.orden LIMIT 1;
  SELECT p.id INTO v_ultimo FROM paso p JOIN programa pg ON pg.id = p.programa_id
   WHERE pg.codigo = 'creche' ORDER BY p.orden DESC LIMIT 1;
  SELECT p.id INTO v_otro_programa FROM paso p JOIN programa pg ON pg.id = p.programa_id
   WHERE pg.codigo = 'primaria' LIMIT 1;
  BEGIN
    INSERT INTO paso_dependencia VALUES (v_primero, v_ultimo);  -- cerraría el círculo
    RAISE EXCEPTION 'FALLO R3: se ha aceptado una dependencia circular';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM LIKE 'FALLO%' THEN RAISE; END IF;
  END;
  BEGIN
    INSERT INTO paso_dependencia VALUES (v_primero, v_primero);  -- de sí mismo
    RAISE EXCEPTION 'FALLO R3: un paso depende de sí mismo';
  EXCEPTION WHEN raise_exception OR check_violation THEN
    IF SQLERRM LIKE 'FALLO%' THEN RAISE; END IF;
  END;
  BEGIN
    INSERT INTO paso_dependencia VALUES (v_primero, v_otro_programa);
    RAISE EXCEPTION 'FALLO R3: dependencia entre programas distintos';
  EXCEPTION WHEN raise_exception THEN
    IF SQLERRM LIKE 'FALLO%' THEN RAISE; END IF;
  END;
  RAISE NOTICE 'OK R3: no se aceptan dependencias circulares ni entre programas';
END $$;

-- Extra · un evento no puede ser de un paso de otro programa ---------------
DO $$
BEGIN
  INSERT INTO evento_paso (profe_id, paso_id, estado, origen)
  SELECT pr.id, p.id, 'en_curso', 'sistema'
  FROM profe pr, paso p JOIN programa pg ON pg.id = p.programa_id
  WHERE pr.codigo = 'P0001' AND pg.codigo = 'primaria' LIMIT 1;
  RAISE EXCEPTION 'FALLO: se ha aceptado un evento de otro programa';
EXCEPTION WHEN raise_exception THEN
  IF SQLERRM LIKE 'FALLO%' THEN RAISE; END IF;
  RAISE NOTICE 'OK extra: los eventos sólo pueden ser de pasos del programa de la profe';
END $$;

-- Extra · el seed tiene entre 15 y 20 profes ------------------------------
DO $$
DECLARE n int;
BEGIN
  SELECT count(*) INTO n FROM profe;
  IF n NOT BETWEEN 15 AND 20 THEN
    RAISE EXCEPTION 'FALLO seed: hay % profes (se esperaban 15-20)', n;
  END IF;
  RAISE NOTICE 'OK seed: % profes', n;
END $$;

ROLLBACK;
