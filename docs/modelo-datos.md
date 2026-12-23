# Modelo de datos (v1)

| Qué | Dónde | Por qué |
|---|---|---|
| Profes, recorridos, pasos, progreso, metadatos de documentos | **Cloud SQL · PostgreSQL 16** | Datos muy relacionales (dependencias entre pasos, joins profe↔paso↔documento), integridad referencial y percentiles en SQL (`percentile_cont`). |
| Ficheros (PDF, fotos, títulos) | **Cloud Storage**, bucket privado, URLs firmadas | Barato, versionado, cifrado; nunca ficheros dentro de la BD. |
| Histórico de la empresa | `historico_raw` → limpieza → `evento_paso` | El archivo viene sucio y con fechas aproximadas: se carga crudo y se limpia en un paso aparte y repetible. |

```mermaid
erDiagram
    PAIS ||--o{ PROGRAMA : ofrece
    PROGRAMA ||--o{ PASO : tiene
    PASO ||--o{ PASO_DEPENDENCIA : "requiere"
    PASO ||--o{ PASO_DOCUMENTO_REQUERIDO : pide
    TIPO_DOCUMENTO ||--o{ PASO_DOCUMENTO_REQUERIDO : ""
    PASO ||--o{ RECURSO : "vídeos del aula"
    PROGRAMA ||--o{ PROFE : sigue
    MIEMBRO_EQUIPO ||--o{ PROFE : orienta
    PROFE ||--|| PROFE_DATOS_PERSONALES : "esquema privado"
    MIEMBRO_EQUIPO ||--o| ACCESO : "login (privado)"
    PROFE ||--o| ACCESO : "login (privado)"
    PROFE ||--o{ PROFE_ASIGNATURA : "secundaria"
    PROFE ||--o{ PROFE_RECURSO : "le asignan"
    RECURSO ||--o{ PROFE_RECURSO : ""
    PROFE ||--o{ EVENTO_PASO : registra
    PASO ||--o{ EVENTO_PASO : ""
    PROFE ||--o{ DOCUMENTO : sube
    TIPO_DOCUMENTO ||--o{ DOCUMENTO : ""

    PAIS { char codigo PK "ISO: IE, FI"
           text nombre
           boolean activo }
    PROGRAMA { smallint id PK
               text codigo "único por país"
               char pais FK }
    PASO { int id PK
           smallint programa_id FK
           text codigo
           smallint orden
           enum responsable }
    PASO_DEPENDENCIA { int paso_id FK
                       int requiere_paso_id FK }
    PROFE { uuid id PK
            text codigo "seudónimo"
            smallint programa_id FK
            date fecha_alta
            enum estado }
    PROFE_RECURSO { uuid profe_id FK
                    int recurso_id FK
                    uuid asignado_por FK }
    MIEMBRO_EQUIPO { uuid id PK
                     text email "con el que entra"
                     enum rol
                     boolean activo }
    PROFE_DATOS_PERSONALES { uuid profe_id PK
                             text nombre
                             text email }
    ACCESO { uuid id PK
             uuid miembro_id FK "o profe_id"
             text password_hash "argon2"
             timestamptz ultimo_login
             timestamptz ultima_actividad }
    EVENTO_PASO { bigint id PK
                  uuid profe_id FK
                  int paso_id FK
                  enum estado
                  date fecha_real "cuando pasó"
                  timestamptz fecha_registro "cuando se apuntó" }
    DOCUMENTO { uuid id PK
                uuid profe_id FK
                int tipo_documento_id FK
                text gcs_uri
                enum estado }
```

## Reglas que hace cumplir la base de datos

Se comprueban en cada PR con `db/tests/test_reglas.sql` (check `database` de la CI).

| Regla | Cómo |
|---|---|
| **R1 · Los eventos no se modifican** | Triggers en `evento_paso` que rechazan `UPDATE`, `DELETE` y `TRUNCATE`; el rol `pn_app` sólo tiene `INSERT`. Un error se corrige con un evento nuevo (manda el último). Una profe con eventos no se puede borrar: se marca `abandono`. |
| **R2 · Datos personales sólo con permiso** | `profe_datos_personales` vive en el esquema `privado`. Sólo el rol `pn_datos_personales` puede leerlo; `pn_app` y `pn_analista` reciben error de permisos. Derecho al olvido = borrar esa fila. |
| **R3 · Sin dependencias en círculo** | Trigger en `paso_dependencia` que recorre los requisitos con `WITH RECURSIVE` y rechaza la fila si cerraría un círculo. También rechaza dependencias entre programas distintos. |
| Extra | Un evento sólo puede ser de un paso del programa de su profe. |

Roles (sin login; los usuarios reales se crean aparte y reciben uno):

| Rol | Puede |
|---|---|
| `pn_app` | Leer y escribir el seguimiento; en `evento_paso` sólo insertar |
| `pn_analista` | Leer el seguimiento |
| `pn_datos_personales` | Lo anterior + leer y editar `privado.profe_datos_personales` |

## Datos de ejemplo

`seed.sql` trae 19 profes inventadas (P0417 + 18 generadas con `scripts/generar_seed_profes.py`) en pasos distintos, con algunas lentas o paradas para que el panel tenga algo que enseñar, y un ejemplo de corrección de un evento (P0005). Con tan pocas profes, varios pasos salen `sin_referencia` (hacen falta 5 casos terminados): se llenarán con el histórico.

## Vistas
- `v_estado_paso`: estado actual de cada paso (último evento).
- `v_paso_bloqueado`: pasos que aún no se pueden empezar y qué les falta.
- `mv_referencia_paso`: P25/P50/P75/P90 de días por paso.
- `v_panel_equipo`: paso actual de cada profe + ritmo (`normal`, `mas_lento` > P75, `parado` > P90).

## Cobertura de los 3 programas oficiales
- **Crèche (0–5 años):** primero el trabajo, luego los papeles. Sin *Teaching Council* ni título oficial de inglés.
  1. Punto de partida → 2. CV y carta → 3. Búsqueda → 4. Oferta y papeles → 5. Mudanza → 6. Llegada.
- **Primaria:** primero el registro oficial, luego el trabajo. Requiere *Teaching Council* + C1 oficial.
  1. Papeles → 2. Solicitud → 3. Espera y número → 4. CV y formulario → 5. Búsqueda → 6. Mudanza y alta.
- **Secundaria:** primero el registro oficial, luego el trabajo. Requiere *Teaching Council* por asignaturas (`PROFE_ASIGNATURA`) + C1 oficial.
  1. Papeles → 2. Solicitud → 3. Espera y número → 4. CV y formulario → 5. Búsqueda → 6. Mudanza y alta.

## Decisiones de diseño sobre el E/R
- **Se mantiene `PROFE_DATOS_PERSONALES` aparte:** cumple la privacidad exigida por la empresa; los datos reales del histórico no incluyen PII ni CV.
- **Se añade `HISTORICO_RAW` (staging):** para ingerir y limpiar el fichero histórico antes de pasarlo a `EVENTO_PASO`.
- **Calidad de fecha en `EVENTO_PASO`:** se recomienda registrar si la fecha es aproximada y su origen (`historico`, `profe`, `equipo`) para no distorsionar los percentiles.
- **`RECURSO` (vídeos del aula):** queda como opcional / fase 2, ya que el MVP se centra en el seguimiento tipo DHL.