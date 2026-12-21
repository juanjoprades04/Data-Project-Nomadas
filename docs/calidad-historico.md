# Calidad del dato · histórico de la empresa

Carga con `scripts/cargar_historico.py --limpiar` (21/12/2026).
Solo cifras agregadas: el fichero y las profes (aunque sean números inventados) no salen de `data/`.

## Resultado

| Concepto | Filas |
|---|---:|
| Filas cargadas en `historico_raw` | 320 |
| Filas descartadas | **0** |
| Filas limpias | 320 |
| · «Empieza con nosotras» → `profe.fecha_alta` | 120 |
| · Hitos → `evento_paso` | 200 |
| Profes creadas | 120 (43 crèche, 77 primaria y secundaria) |

## Por qué no se ha descartado nada

El fichero llega ya preparado por la empresa. Se ha comprobado y:

- Las 320 fechas (`fecha` e `inicio`) tienen formato `aaaa-mm-dd` y son fechas reales.
- No hay vacíos ni duplicados (ni exactos ni por profe + paso).
- Cada profe tiene un solo programa y un solo `inicio`; su fila «Empieza con nosotras» coincide con `inicio`.
- Ninguna fecha es anterior al día de alta de su profe.
- Todos los pasos pertenecen a su programa.
- El `.xlsx` y el `.csv` son idénticos fila a fila. El CSV trae BOM (el script lo quita).

La limpieza está preparada para cuando llegue una versión sucia. Motivos de descarte que cubre (probados con un
fichero sintético): `profe_vacio`, `programa_no_reconocido`, `programa_incoherente_con_la_profe`,
`paso_no_reconocido`, `paso_no_pertenece_al_programa`, `paso_sin_equivalente_en_catalogo`, `fecha_vacia`,
`fecha_ilegible_o_imposible`, `fecha_fuera_de_rango` (fuera de 2015–2035), `profe_sin_fecha_de_alta`,
`duplicado_exacto` y `duplicado_con_fecha_distinta`.
Formatos de fecha que acepta: `aaaa-mm-dd`, `dd/mm/aaaa` (también con `-` o `.`) y número de serie de Excel.

## Lo que sí se ha marcado (cargado, con aviso en `evento_paso`)

`evento_paso` no tiene columna de fiabilidad ni de anomalía, así que la marca va en `fecha_aproximada` y en `nota`.

| Marca | Eventos | Cómo se ve |
|---|---:|---|
| Fecha aproximada (fiabilidad **media**) | 34 | `fecha_aproximada = true`, nota `fiabilidad=media` |
| Fecha dudosa (fiabilidad **baja**) | 5 | `fecha_aproximada = true`, nota `fiabilidad=baja` |
| Paso fuera de orden | 5 | nota `paso_fuera_de_orden` |
| Fecha anterior al alta | 0 | — |

Los 5 pasos fuera de orden: 3 «Primera oferta» de primaria anteriores al número del Teaching Council y 2 «Llega a
Irlanda» de crèche anteriores a la entrevista o a la oferta. **No se descartan**: según la empresa pueden ser reales
o un error de fecha. Decisión pendiente del equipo.

## Decisiones tomadas que hay que confirmar

1. **Hitos ≠ pasos del catálogo.** El fichero trae hitos con fecha; `scripts/limpiar_historico.sql` (sección 1) los
   traduce a pasos de `paso`. Es una propuesta; si un código no existe, el script se para y lo dice.
2. **«Empieza con nosotras»** no es un evento: es `profe.fecha_alta`.
3. **«primaria y secundaria»** se carga como programa `primaria` (el fichero no distingue).
4. **Estado de las profes históricas:** `finalizada`, para que no salgan como «paradas» en `v_panel_equipo`
   (sus fechas están movidas y no sirven para compararlas con hoy).
5. **`mv_referencia_paso` no excluye** las fechas dudosas ni los pasos fuera de orden (solo descarta duraciones negativas).

## Cosas a tener en cuenta al usar los percentiles

- Que falte un paso **no** es abandono: puede que aún no haya llegado o que no conste la fecha.
- Las fechas están movidas por profe: solo valen las **diferencias** entre pasos de la misma profe.
- Las profes que empezaron hace poco (`tiempo_desde_que_empezo` < 6 meses) aún no han podido llegar a los últimos
  pasos, así que esos pasos se miden con menos casos y con los más rápidos.
- `tiempo_desde_que_empezo` se carga en `historico_raw` pero no pasa a las tablas de seguimiento.
