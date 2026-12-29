-- =====================================================================
-- Profes Nómadas · Data Project 1 · Grupo 4
-- Esquema PostgreSQL (Cloud SQL). v1: v0 + reglas reforzadas (semana 1).
--
-- Ideas clave:
--  1. Los recorridos (programas, pasos y dependencias) son DATOS, no código:
--     añadir un país o un programa nuevo = insertar filas.
--  2. Los datos personales están separados del seguimiento (RGPD):
--     la analítica sólo usa el id seudónimo de la profe.
--  3. Cada cambio de un paso se guarda como evento con DOS fechas:
--     cuándo pasó de verdad y cuándo se apuntó (lo pide la empresa).
--  4. Los ficheros viven en Cloud Storage; aquí sólo sus metadatos.
--
-- Reglas que la propia base de datos hace cumplir (tests en db/tests/):
--  R1. evento_paso es de solo inserción: ni UPDATE, ni DELETE, ni TRUNCATE.
--  R2. Los datos personales viven en el esquema "privado"; sólo el rol
--      pn_datos_personales puede leerlos.
--  R3. No puede haber dependencias en círculo entre pasos.
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;  -- gen_random_uuid()

-- Esquema aparte para los datos personales (R2)
CREATE SCHEMA privado;

-- Roles "grupo" (NOLOGIN). Los usuarios reales (la API, cada persona)
-- se crean aparte y reciben uno de estos roles. Los roles son de todo el
-- servidor, por eso sólo se crean si no existen.
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pn_app') THEN
    CREATE ROLE pn_app NOLOGIN;               -- la API (backend)
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pn_analista') THEN
    CREATE ROLE pn_analista NOLOGIN;          -- consultas y panel, sin datos personales
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'pn_datos_personales') THEN
    CREATE ROLE pn_datos_personales NOLOGIN;  -- quien sí puede ver nombre, email, teléfono
  END IF;
END $$;

-- ---------------------------------------------------------------------
-- Tipos
-- ---------------------------------------------------------------------
CREATE TYPE responsable_paso AS ENUM ('profe', 'equipo', 'profe_y_equipo', 'externo');
CREATE TYPE estado_paso      AS ENUM ('pendiente', 'en_curso', 'hecho', 'no_aplica');
CREATE TYPE estado_profe     AS ENUM ('activa', 'pausada', 'finalizada', 'abandono');
CREATE TYPE rol_equipo       AS ENUM ('admin', 'orientadora');
CREATE TYPE estado_documento AS ENUM ('subido', 'en_revision', 'aprobado', 'rechazado');
CREATE TYPE origen_evento    AS ENUM ('profe', 'equipo', 'importacion', 'sistema');

-- ---------------------------------------------------------------------
-- 1. CATÁLOGO DE RECORRIDOS (configuración, no código)
-- ---------------------------------------------------------------------
-- Países a los que se lleva profes. Añadir uno = insertar una fila.
CREATE TABLE pais (
    codigo      CHAR(2) PRIMARY KEY CHECK (codigo ~ '^[A-Z]{2}$'),  -- ISO 3166-1: 'IE', 'FI'
    nombre      TEXT NOT NULL UNIQUE,
    activo      BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE programa (
    id          SMALLSERIAL PRIMARY KEY,
    codigo      TEXT NOT NULL,                   -- 'creche', 'primaria', 'secundaria'
    nombre      TEXT NOT NULL,
    pais        CHAR(2) NOT NULL DEFAULT 'IE' REFERENCES pais(codigo),
    activo      BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (pais, codigo)                        -- cada país puede tener su 'primaria'
);

CREATE TABLE paso (
    id           SERIAL PRIMARY KEY,
    programa_id  SMALLINT NOT NULL REFERENCES programa(id),
    codigo       TEXT NOT NULL,                  -- 'papeles', 'solicitud_tc', ...
    nombre       TEXT NOT NULL,
    descripcion  TEXT,
    orden        SMALLINT NOT NULL,              -- orden de visualización
    responsable  responsable_paso NOT NULL,      -- "Depende de:" de las slides
    depende_de_externo TEXT,                     -- p.ej. 'Teaching Council', 'universidad'
    UNIQUE (programa_id, codigo),
    UNIQUE (programa_id, orden)
);

-- Dependencias entre pasos (grafo). Un paso queda BLOQUEADO
-- hasta que todos sus requisitos estén 'hecho'. Permite pasos en paralelo.
CREATE TABLE paso_dependencia (
    paso_id          INT NOT NULL REFERENCES paso(id) ON DELETE CASCADE,
    requiere_paso_id INT NOT NULL REFERENCES paso(id) ON DELETE CASCADE,
    PRIMARY KEY (paso_id, requiere_paso_id),
    CHECK (paso_id <> requiere_paso_id)
);

-- R3: sin dependencias en círculo (A -> B -> C -> A).
-- Antes de guardar "paso_id requiere requiere_paso_id", recorremos hacia
-- atrás todo lo que requiere_paso_id ya necesita. Si en ese camino aparece
-- paso_id, cerraríamos un círculo y se rechaza. También exige que los dos
-- pasos sean del mismo programa.
CREATE FUNCTION fn_paso_dependencia_sin_ciclos() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    -- Evita que dos inserciones a la vez creen un círculo entre las dos.
    LOCK TABLE paso_dependencia IN SHARE ROW EXCLUSIVE MODE;

    IF (SELECT programa_id FROM paso WHERE id = NEW.paso_id)
       <> (SELECT programa_id FROM paso WHERE id = NEW.requiere_paso_id) THEN
        RAISE EXCEPTION 'Dependencia entre programas distintos (paso % y paso %)',
            NEW.paso_id, NEW.requiere_paso_id;
    END IF;

    IF EXISTS (
        WITH RECURSIVE antecesores(id) AS (
            SELECT NEW.requiere_paso_id
            UNION
            SELECT d.requiere_paso_id
            FROM paso_dependencia d
            JOIN antecesores a ON d.paso_id = a.id
        )
        SELECT 1 FROM antecesores WHERE id = NEW.paso_id
    ) THEN
        RAISE EXCEPTION 'Dependencia circular: el paso % ya depende (directa o indirectamente) del paso %',
            NEW.requiere_paso_id, NEW.paso_id;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_paso_dependencia_sin_ciclos
BEFORE INSERT OR UPDATE ON paso_dependencia
FOR EACH ROW EXECUTE FUNCTION fn_paso_dependencia_sin_ciclos();

-- Sub-tareas / documentos de un paso (p.ej. en "Papeles": título, notas,
-- guías docentes, C1). Sirve para la checklist y para bloquear el paso.
CREATE TABLE tipo_documento (
    id      SERIAL PRIMARY KEY,
    codigo  TEXT NOT NULL UNIQUE,                -- 'guias_docentes', 'c1_ingles', 'garda_vetting'
    nombre  TEXT NOT NULL,
    caduca_en_dias INT                           -- p.ej. Garda Vetting: 30
);

CREATE TABLE paso_documento_requerido (
    paso_id           INT NOT NULL REFERENCES paso(id) ON DELETE CASCADE,
    tipo_documento_id INT NOT NULL REFERENCES tipo_documento(id),
    obligatorio       BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (paso_id, tipo_documento_id)
);

-- Material del aula (vídeos) asociado a cada paso -> "asignación automática"
CREATE TABLE recurso (
    id       SERIAL PRIMARY KEY,
    paso_id  INT REFERENCES paso(id) ON DELETE SET NULL,
    titulo   TEXT NOT NULL,
    tipo     TEXT NOT NULL CHECK (tipo IN ('video', 'documento', 'enlace')),
    url      TEXT NOT NULL
);

-- ---------------------------------------------------------------------
-- 2. PERSONAS
-- ---------------------------------------------------------------------
CREATE TABLE miembro_equipo (
    id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nombre  TEXT NOT NULL,
    email   TEXT NOT NULL UNIQUE,
    rol     rol_equipo NOT NULL DEFAULT 'orientadora',
    activo  BOOLEAN NOT NULL DEFAULT TRUE      -- FALSE = ya no puede entrar (no se borra)
);

-- Seudónimo: lo único que usa la analítica.
CREATE TABLE profe (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    codigo             TEXT NOT NULL UNIQUE,          -- 'P0417' (o el id del histórico)
    programa_id        SMALLINT NOT NULL REFERENCES programa(id),
    fecha_alta         DATE NOT NULL,                 -- día que empezó con PN
    estado             estado_profe NOT NULL DEFAULT 'activa',
    vive_en_destino    BOOLEAN NOT NULL DEFAULT FALSE,-- se salta la mudanza
    orientadora_id     UUID REFERENCES miembro_equipo(id),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Datos personales: tabla aparte EN OTRO ESQUEMA (privado), acceso restringido
-- (R2), borrable (derecho al olvido) sin romper el histórico: se borra esta
-- fila y el seguimiento queda con el seudónimo. En el prototipo sólo perfiles inventados.
CREATE TABLE privado.profe_datos_personales (
    profe_id   UUID PRIMARY KEY REFERENCES profe(id) ON DELETE CASCADE,
    nombre     TEXT NOT NULL,
    email      TEXT UNIQUE,
    telefono   TEXT
);

-- Login propio (R2: también en "privado"). Una cuenta es de una persona del
-- equipo o de una profe, nunca de las dos. La contraseña se guarda cifrada
-- (argon2) y queda vacía hasta que la persona activa su invitación.
CREATE TABLE privado.acceso (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    miembro_id        UUID UNIQUE REFERENCES miembro_equipo(id) ON DELETE CASCADE,
    profe_id          UUID UNIQUE REFERENCES profe(id) ON DELETE CASCADE,
    password_hash     TEXT,
    activado_en       TIMESTAMPTZ,                -- cuándo eligió su contraseña
    ultimo_login      TIMESTAMPTZ,                -- última vez que entró con contraseña
    ultima_actividad  TIMESTAMPTZ,                -- última vez que usó la aplicación
    CHECK ((miembro_id IS NULL) <> (profe_id IS NULL))
);

-- Enlace de activación: sirve una vez y caduca. Se guarda el hash del código,
-- nunca el código, para que quien lea la tabla no pueda usarlo.
CREATE TABLE privado.invitacion (
    codigo_hash  TEXT PRIMARY KEY,
    acceso_id    UUID NOT NULL REFERENCES privado.acceso(id) ON DELETE CASCADE,
    creada_en    TIMESTAMPTZ NOT NULL DEFAULT now(),
    caduca_en    TIMESTAMPTZ NOT NULL,
    usada_en     TIMESTAMPTZ
);

-- Sesión abierta (va en una cookie). Igual: sólo el hash del código. Borrar
-- la fila cierra la sesión al momento (logout o persona desactivada).
CREATE TABLE privado.sesion (
    codigo_hash  TEXT PRIMARY KEY,
    acceso_id    UUID NOT NULL REFERENCES privado.acceso(id) ON DELETE CASCADE,
    creada_en    TIMESTAMPTZ NOT NULL DEFAULT now(),
    caduca_en    TIMESTAMPTZ NOT NULL
);
CREATE INDEX ON privado.sesion (acceso_id);
CREATE INDEX ON privado.invitacion (acceso_id);

-- Estado del acceso de cada cuenta, para ver quién está esperando a activar o ha
-- dejado de entrar. La cuenta se crea al invitar: quien no tiene fila en acceso
-- está "sin invitar" (lo resuelve quien hace el JOIN).
CREATE VIEW privado.v_acceso AS
SELECT a.id AS acceso_id, a.miembro_id, a.profe_id,
       CASE
         WHEN a.password_hash IS NOT NULL THEN 'activa'
         WHEN EXISTS (SELECT 1 FROM privado.invitacion i
                      WHERE i.acceso_id = a.id AND i.usada_en IS NULL AND i.caduca_en > now())
           THEN 'invitada'
         ELSE 'invitacion_caducada'
       END AS estado,
       a.ultimo_login, a.ultima_actividad
FROM privado.acceso a;

-- Secundaria: el registro va por asignaturas
CREATE TABLE profe_asignatura (
    profe_id    UUID NOT NULL REFERENCES profe(id) ON DELETE CASCADE,
    asignatura  TEXT NOT NULL,
    PRIMARY KEY (profe_id, asignatura)
);

-- Recursos asignados a mano a una profe concreta (un vídeo, una explicación…),
-- además de los que ya le tocan por el paso en el que está (recurso.paso_id).
CREATE TABLE profe_recurso (
    profe_id      UUID NOT NULL REFERENCES profe(id) ON DELETE CASCADE,
    recurso_id    INT  NOT NULL REFERENCES recurso(id) ON DELETE CASCADE,
    asignado_por  UUID REFERENCES miembro_equipo(id),
    asignado_en   TIMESTAMPTZ NOT NULL DEFAULT now(),
    nota          TEXT,                              -- p.ej. 'Mírate esto antes de la entrevista'
    PRIMARY KEY (profe_id, recurso_id)
);

-- ---------------------------------------------------------------------
-- 3. SEGUIMIENTO (el "paquete de DHL")
-- ---------------------------------------------------------------------
-- Log inmutable: cada cambio de estado es una fila nueva. Nunca UPDATE (R1).
-- Si algo se apuntó mal, se añade un evento nuevo con el estado bueno:
-- v_estado_paso se queda con el último. El error queda en el historial.
-- Sin ON DELETE CASCADE: una profe con eventos no se borra (se marca
-- 'abandono' y, si pide el olvido, se borran sus datos personales).
CREATE TABLE evento_paso (
    id              BIGSERIAL PRIMARY KEY,
    profe_id        UUID NOT NULL REFERENCES profe(id),
    paso_id         INT  NOT NULL REFERENCES paso(id),
    estado          estado_paso NOT NULL,
    fecha_real      DATE,                          -- el día que pasó de verdad (puede faltar)
    fecha_registro  TIMESTAMPTZ NOT NULL DEFAULT now(), -- el día que se apuntó
    fecha_aproximada BOOLEAN NOT NULL DEFAULT FALSE,     -- histórico reconstruido
    origen          origen_evento NOT NULL,
    registrado_por  UUID REFERENCES miembro_equipo(id),  -- NULL si lo marca la profe
    nota            TEXT
);
CREATE INDEX ix_evento_profe_paso ON evento_paso (profe_id, paso_id, fecha_registro DESC);

-- R1: los eventos no se pueden modificar ni borrar, lo intente quien lo intente.
CREATE FUNCTION fn_evento_inmutable() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'evento_paso es de solo inserción: % no permitido. Para corregir, añade un evento nuevo.', TG_OP;
END $$;

CREATE TRIGGER trg_evento_no_update_delete
BEFORE UPDATE OR DELETE ON evento_paso
FOR EACH ROW EXECUTE FUNCTION fn_evento_inmutable();

CREATE TRIGGER trg_evento_no_truncate
BEFORE TRUNCATE ON evento_paso
FOR EACH STATEMENT EXECUTE FUNCTION fn_evento_inmutable();

-- Un evento sólo puede ser de un paso del programa de esa profe.
CREATE FUNCTION fn_evento_mismo_programa() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF (SELECT programa_id FROM profe WHERE id = NEW.profe_id)
       <> (SELECT programa_id FROM paso WHERE id = NEW.paso_id) THEN
        RAISE EXCEPTION 'El paso % no es del programa de la profe %', NEW.paso_id, NEW.profe_id;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER trg_evento_mismo_programa
BEFORE INSERT ON evento_paso
FOR EACH ROW EXECUTE FUNCTION fn_evento_mismo_programa();

-- Estado actual de cada paso de cada profe = último evento.
CREATE VIEW v_estado_paso AS
SELECT DISTINCT ON (e.profe_id, e.paso_id)
       e.profe_id, e.paso_id, e.estado, e.fecha_real, e.fecha_registro
FROM evento_paso e
ORDER BY e.profe_id, e.paso_id, e.fecha_registro DESC, e.id DESC;

-- Pasos bloqueados: algún requisito no está 'hecho'
CREATE VIEW v_paso_bloqueado AS
SELECT pr.id AS profe_id, d.paso_id,
       array_agg(d.requiere_paso_id) AS faltan
FROM profe pr
JOIN paso p            ON p.programa_id = pr.programa_id
JOIN paso_dependencia d ON d.paso_id = p.id
LEFT JOIN v_estado_paso s
       ON s.profe_id = pr.id AND s.paso_id = d.requiere_paso_id
WHERE s.estado IS DISTINCT FROM 'hecho'
  AND s.estado IS DISTINCT FROM 'no_aplica'
GROUP BY pr.id, d.paso_id;

-- ---------------------------------------------------------------------
-- 4. DOCUMENTOS (ficheros en Cloud Storage)
-- ---------------------------------------------------------------------
CREATE TABLE documento (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profe_id          UUID NOT NULL REFERENCES profe(id) ON DELETE CASCADE,
    tipo_documento_id INT  NOT NULL REFERENCES tipo_documento(id),
    paso_id           INT  REFERENCES paso(id),
    gcs_uri           TEXT NOT NULL UNIQUE,         -- gs://bucket/profes/<uuid>/<doc>
    nombre_archivo    TEXT NOT NULL,
    mime_type         TEXT NOT NULL,
    tamano_bytes      BIGINT NOT NULL CHECK (tamano_bytes > 0),
    estado            estado_documento NOT NULL DEFAULT 'subido',
    fecha_emision     DATE,                         -- para calcular caducidad
    subido_por_profe  BOOLEAN NOT NULL DEFAULT TRUE,
    revisado_por      UUID REFERENCES miembro_equipo(id),
    comentario_revision TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_documento_profe ON documento (profe_id);

-- ---------------------------------------------------------------------
-- 5. ANALÍTICA: histórico crudo + duraciones de referencia
-- ---------------------------------------------------------------------
-- Carga tal cual del archivo que da la empresa (staging, sin limpiar).
CREATE TABLE historico_raw (
    id                       BIGSERIAL PRIMARY KEY,
    id_profe                 TEXT,
    programa                 TEXT,
    paso                     TEXT,
    fecha                    TEXT,      -- texto: viene sucio / aproximado
    fecha_inicio             TEXT,
    fiabilidad               TEXT,      -- alta / media / baja
    tiempo_desde_que_empezo  TEXT,
    cargado_en               TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Duración de cada paso (días entre que se completa el paso anterior
-- y se completa este). Base para percentiles.
CREATE VIEW v_duracion_paso AS
WITH hechos AS (
    SELECT s.profe_id, s.paso_id, p.programa_id, p.orden, s.fecha_real
    FROM v_estado_paso s JOIN paso p ON p.id = s.paso_id
    WHERE s.estado = 'hecho' AND s.fecha_real IS NOT NULL
)
SELECT h.profe_id, h.paso_id,
       h.fecha_real - COALESCE(
           LAG(h.fecha_real) OVER (PARTITION BY h.profe_id ORDER BY h.orden),
           pr.fecha_alta) AS dias
FROM hechos h JOIN profe pr ON pr.id = h.profe_id;

-- Percentiles por paso: P25-P75 normal, >P75 más lento, >P90 parado.
CREATE MATERIALIZED VIEW mv_referencia_paso AS
SELECT paso_id,
       count(*) AS n,
       percentile_cont(0.25) WITHIN GROUP (ORDER BY dias) AS p25,
       percentile_cont(0.50) WITHIN GROUP (ORDER BY dias) AS p50,
       percentile_cont(0.75) WITHIN GROUP (ORDER BY dias) AS p75,
       percentile_cont(0.90) WITHIN GROUP (ORDER BY dias) AS p90
FROM v_duracion_paso
WHERE dias >= 0
GROUP BY paso_id;

-- Panel del equipo: paso actual de cada profe y su ritmo.
CREATE VIEW v_panel_equipo AS
WITH actual AS (
    SELECT DISTINCT ON (pr.id)
           pr.id AS profe_id, pr.codigo, pr.programa_id, pr.orientadora_id,
           p.id AS paso_id, p.nombre AS paso,
           COALESCE(
             (SELECT max(s2.fecha_real) FROM v_estado_paso s2
               WHERE s2.profe_id = pr.id AND s2.estado = 'hecho'),
             pr.fecha_alta) AS desde
    FROM profe pr
    JOIN paso p ON p.programa_id = pr.programa_id
    LEFT JOIN v_estado_paso s ON s.profe_id = pr.id AND s.paso_id = p.id
    WHERE pr.estado = 'activa'
      AND s.estado IS DISTINCT FROM 'hecho'
      AND s.estado IS DISTINCT FROM 'no_aplica'
    ORDER BY pr.id, p.orden
)
SELECT a.*, (CURRENT_DATE - a.desde) AS dias_en_paso,
       CASE
         WHEN r.n IS NULL OR r.n < 5           THEN 'sin_referencia'
         WHEN CURRENT_DATE - a.desde > r.p90   THEN 'parado'
         WHEN CURRENT_DATE - a.desde > r.p75   THEN 'mas_lento'
         ELSE 'normal'
       END AS ritmo
FROM actual a
LEFT JOIN mv_referencia_paso r ON r.paso_id = a.paso_id;

-- ---------------------------------------------------------------------
-- 6. PERMISOS
-- ---------------------------------------------------------------------
-- R2: nadie entra en "privado" salvo pn_datos_personales.
REVOKE ALL ON SCHEMA privado FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA privado FROM PUBLIC;

GRANT USAGE ON SCHEMA public TO pn_app, pn_analista, pn_datos_personales;

-- pn_analista: sólo lectura del seguimiento.
GRANT SELECT ON ALL TABLES IN SCHEMA public TO pn_analista;

-- pn_app (la API): lee y escribe, pero en evento_paso SÓLO inserta (R1).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO pn_app;
REVOKE UPDATE, DELETE, TRUNCATE ON evento_paso FROM pn_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO pn_app;

-- pn_datos_personales: el seguimiento y además los datos personales.
GRANT SELECT ON ALL TABLES IN SCHEMA public TO pn_datos_personales;
GRANT USAGE ON SCHEMA privado TO pn_datos_personales;
GRANT SELECT, INSERT, UPDATE, DELETE ON privado.profe_datos_personales TO pn_datos_personales;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON privado.acceso, privado.invitacion, privado.sesion TO pn_datos_personales;
GRANT SELECT ON privado.v_acceso TO pn_datos_personales;
