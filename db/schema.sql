-- =====================================================================
-- Profes Nómadas · Data Project 1 · Grupo 4
-- Esquema PostgreSQL (Cloud SQL). Propuesta v0 para discutir en equipo.
--
-- Ideas clave:
--  1. Los recorridos (programas, pasos y dependencias) son DATOS, no código:
--     añadir un país o un programa nuevo = insertar filas.
--  2. Los datos personales están separados del seguimiento (RGPD):
--     la analítica sólo usa el id seudónimo de la profe.
--  3. Cada cambio de un paso se guarda como evento con DOS fechas:
--     cuándo pasó de verdad y cuándo se apuntó (lo pide la empresa).
--  4. Los ficheros viven en Cloud Storage; aquí sólo sus metadatos.
-- =====================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;  -- gen_random_uuid()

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
CREATE TABLE programa (
    id          SMALLSERIAL PRIMARY KEY,
    codigo      TEXT NOT NULL UNIQUE,            -- 'creche', 'primaria', 'secundaria'
    nombre      TEXT NOT NULL,
    pais        CHAR(2) NOT NULL DEFAULT 'IE',   -- ISO 3166; preparado para otros países
    activo      BOOLEAN NOT NULL DEFAULT TRUE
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
    activo  BOOLEAN NOT NULL DEFAULT TRUE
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

-- Datos personales: tabla aparte, acceso restringido, borrable (derecho al olvido)
-- sin romper el histórico. En el prototipo sólo perfiles inventados.
CREATE TABLE profe_datos_personales (
    profe_id   UUID PRIMARY KEY REFERENCES profe(id) ON DELETE CASCADE,
    nombre     TEXT NOT NULL,
    email      TEXT UNIQUE,
    telefono   TEXT,
    auth_uid   TEXT UNIQUE                            -- id en el proveedor de login
);

-- Secundaria: el registro va por asignaturas
CREATE TABLE profe_asignatura (
    profe_id    UUID NOT NULL REFERENCES profe(id) ON DELETE CASCADE,
    asignatura  TEXT NOT NULL,
    PRIMARY KEY (profe_id, asignatura)
);

-- ---------------------------------------------------------------------
-- 3. SEGUIMIENTO (el "paquete de DHL")
-- ---------------------------------------------------------------------
-- Log inmutable: cada cambio de estado es una fila nueva. Nunca UPDATE.
CREATE TABLE evento_paso (
    id              BIGSERIAL PRIMARY KEY,
    profe_id        UUID NOT NULL REFERENCES profe(id) ON DELETE CASCADE,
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
