# Modelo de datos (v0)

| Qué | Dónde | Por qué |
|---|---|---|
| Profes, recorridos, pasos, progreso, metadatos de documentos | **Cloud SQL · PostgreSQL 16** | Datos muy relacionales (dependencias entre pasos, joins profe↔paso↔documento), integridad referencial y percentiles en SQL (`percentile_cont`). |
| Ficheros (PDF, fotos, títulos) | **Cloud Storage**, bucket privado, URLs firmadas | Barato, versionado, cifrado; nunca ficheros dentro de la BD. |
| Histórico de la empresa | `historico_raw` → limpieza → `evento_paso` | El archivo viene sucio y con fechas aproximadas: se carga crudo y se limpia en un paso aparte y repetible. |

```mermaid
erDiagram
    PROGRAMA ||--o{ PASO : tiene
    PASO ||--o{ PASO_DEPENDENCIA : "requiere"
    PASO ||--o{ PASO_DOCUMENTO_REQUERIDO : pide
    TIPO_DOCUMENTO ||--o{ PASO_DOCUMENTO_REQUERIDO : ""
    PASO ||--o{ RECURSO : "vídeos del aula"
    PROGRAMA ||--o{ PROFE : sigue
    MIEMBRO_EQUIPO ||--o{ PROFE : orienta
    PROFE ||--|| PROFE_DATOS_PERSONALES : "PII aparte"
    PROFE ||--o{ PROFE_ASIGNATURA : "secundaria"
    PROFE ||--o{ EVENTO_PASO : registra
    PASO ||--o{ EVENTO_PASO : ""
    PROFE ||--o{ DOCUMENTO : sube
    TIPO_DOCUMENTO ||--o{ DOCUMENTO : ""

    PROGRAMA { smallint id PK
               text codigo
               char pais }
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
    PROFE_DATOS_PERSONALES { uuid profe_id PK
                             text nombre
                             text email }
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