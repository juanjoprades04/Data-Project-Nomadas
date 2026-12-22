# Indicadores de gestión de Profes Nómadas

Las [vistas de gestión](../db/views/gestion.sql) permiten consultar qué trámites tiene abiertos cada profesor, qué le falta para avanzar y qué casos requieren atención.

| Vista | Información que ofrece |
|---|---|
| `v_gestion_progreso` | Avance, pasos en curso y próximos pasos disponibles por profesor |
| `v_gestion_pasos` | Estado, responsable, fechas y requisitos de cada paso del programa |
| `v_gestion_acciones` | Acciones pendientes y motivos de bloqueo |
| `v_gestion_documentos` | Situación de la última entrega de cada tipo de documento obligatorio |
| `v_gestion_duraciones` | Inicio, fin, días transcurridos y calidad de las fechas |
| `v_gestion_referencias` | Muestra, media y percentiles por paso, programa y país |
| `v_gestion_ritmo` | Clasificación temporal de cada paso evaluable |
| `v_gestion_alertas` | Profesores activos con ritmo lento o parado |
| `v_gestion_cuellos_botella` | Retrasos por paso y expedientes que dependen de él |
| `v_gestion_resumen` | Totales de profesores, expedientes por estado y profesores por ritmo |

## Avance y bloqueos

Cada profesor aparece con todos los pasos de su programa. El último evento registrado determina el estado del paso. Si todavía no hay eventos, figura como pendiente.

Un requisito se considera satisfecho cuando está hecho o marcado como no aplicable. Varios pasos pueden estar disponibles o en curso a la vez. Los bloqueados también cuentan como pendientes o iniciados, por lo que sumarlos de nuevo duplicaría el recuento.

**Avance sobre pasos aplicables** = 100 × pasos completados / (pasos del programa − pasos no aplicables).

Por ejemplo, completar uno de seis pasos aplicables supone un avance del 16,67 %. Sin pasos aplicables, el porcentaje queda en `NULL`. El modelo identifica documentos obligatorios, pero todavía no distingue pasos obligatorios de opcionales ni registra la validación del paso.

## Duración y ritmo

La duración observada se mide en días naturales entre el inicio y el cierre del mismo trámite. Para un paso abierto, `v_gestion_reloj` toma como referencia la fecha actual o la fijada en las pruebas. Completar otro paso en paralelo no reinicia el contador.

Las fechas desconocidas, aproximadas o incoherentes y las correcciones ambiguas detectadas quedan fuera del cálculo. Los campos `*_hitos` muestran intervalos entre acontecimientos a partir de `mv_referencia_paso` y `v_duracion_paso`. Estos intervalos no se usan para generar alertas.

Se evalúan los pasos en curso sin bloqueos de expedientes activos. P75 y P90 son los percentiles 75 y 90 de las duraciones observadas para el mismo paso. El mínimo de cinco observaciones es provisional.

| Condición | Ritmo |
|---|---|
| Inicio desconocido o poco fiable, o menos de cinco observaciones válidas | SIN_DATOS |
| Días ≤ P75 | NORMAL |
| P75 < días ≤ P90 | LENTO |
| Días > P90 | PARADO |

El resumen asigna a cada profesor activo la alerta más alta entre sus pasos evaluables. Si ninguno se puede evaluar, figura como `SIN_DATOS`. Los expedientes pausados, finalizados o abandonados se cuentan aparte. El modelo actual admite un expediente por profesor.

El porcentaje de retrasos de un paso divide los casos lentos y parados entre los casos evaluables. Sin casos evaluables queda en `NULL`. Cada requisito cuenta una sola vez por expediente aunque bloquee varios pasos.

## Ejecución y pruebas

Usar PostgreSQL 16 con el [esquema](../db/schema.sql) y los [datos sintéticos](../db/seed.sql) ya cargados. Mantener el histórico y los datos operativos en bases separadas. `v_gestion_fuente` detecta eventos importados, pero no distingue los sintéticos de los operativos.

Desde la raíz del proyecto, con `psql` conectado a la base de demostración, ejecutar los comandos en orden. El segundo actualiza las referencias entre hitos tras la carga de eventos.

```sh
psql -X -v ON_ERROR_STOP=1 -1 -f db/views/gestion.sql
psql -X -v ON_ERROR_STOP=1 -c "REFRESH MATERIALIZED VIEW mv_referencia_paso;"
psql -X -v ON_ERROR_STOP=1 -f db/queries/demo_gestion.sql
psql -X -v ON_ERROR_STOP=1 -f db/tests/test_gestion.sql
```

En pgAdmin se pueden abrir las [consultas de demostración](../db/queries/demo_gestion.sql) y ejecutar cada una con F5. Para las [pruebas automatizadas](../db/tests/test_gestion.sql) se necesita `psql` y permiso para crear esquemas y roles. Las pruebas usan [datos sintéticos](../db/tests/fixtures_gestion.sql) y revierten los cambios al terminar.
