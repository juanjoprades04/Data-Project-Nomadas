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
