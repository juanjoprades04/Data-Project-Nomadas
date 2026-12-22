-- Solo entorno sintético. Se puede seleccionar cada consulta en pgAdmin.
-- 1. ¿Dónde está cada profe y qué puede empezar?
SELECT codigo, pais, programa, estado_general, pasos_actuales, disponibles,
       completados, aplicables, porcentaje_aplicables, bloqueados, ritmo
FROM v_gestion_progreso ORDER BY codigo;

-- 2. ¿A quién atender primero y por qué?
SELECT codigo, programa, paso, fecha_inicio, dias_transcurridos, n, p75, p90, ritmo
FROM v_gestion_ritmo
WHERE ritmo IN ('LENTO','PARADO')
ORDER BY (ritmo = 'PARADO') DESC, dias_transcurridos DESC, codigo;

-- 3. ¿Cuánto tarda cada paso? Las columnas *_hitos son otra métrica.
SELECT pais, programa, paso, n, media, p25, p50, p75, p90,
       n_hitos, media_hitos, p50_hitos, p90_hitos
FROM v_gestion_referencias
WHERE n > 0 OR n_hitos IS NOT NULL
ORDER BY programa, paso;

-- 4. ¿Qué impide avanzar? Retirar el filtro para consultar todos los casos.
SELECT codigo, paso, situacion, accion, responsable, depende_de_externo,
       requisitos, documentos_pendientes
FROM v_gestion_acciones WHERE codigo IN ('P0417','VACIA')
ORDER BY codigo, orden;

-- Cambiar ORDER BY a p50, p90, retrasados o porcentaje_retrasados DESC NULLS LAST.
SELECT programa, paso, n, p50, p90, evaluables, retrasados,
       porcentaje_retrasados, expedientes_bloqueados
FROM v_gestion_cuellos_botella
WHERE n >= 5 OR expedientes_bloqueados > 0
ORDER BY expedientes_bloqueados DESC, programa, paso;

SELECT * FROM v_gestion_resumen;
