// Reglas de los eventos, sin nada de pantalla: así se prueban en Node
// (tests/seguimiento.test.js).
//
// Un evento no se edita ni se borra (regla R1). El estado de un paso es el de su último
// evento, y corregir es añadir otro evento que dice a cuál corrige y por qué.

// El último evento de cada paso: { [paso_id]: evento }. El historial de la API viene del
// más reciente al más antiguo, así que es el primero que aparece.
export function ultimosPorPaso(eventos) {
  const ultimos = {};
  for (const e of eventos) ultimos[e.paso_id] ??= e;
  return ultimos;
}

// Los ids de los eventos que otro ha corregido. La API lo deja escrito en la nota:
// "Corrige el evento #12: motivo".
export function idsCorregidos(eventos) {
  const ids = eventos.map((e) => e.nota?.match(/^Corrige el evento #(\d+):/)?.[1]);
  return new Set(ids.filter(Boolean).map(Number));
}

// Lo que se propone al registrar: lo normal es empezar un paso y luego terminarlo.
export function siguienteEstado(estado) {
  return estado === "en_curso" ? "hecho" : "en_curso";
}

// Un paso que vuelve a "pendiente" no ha pasado ningún día: va sin fecha. Y sin fecha no
// hay nada que sea aproximado (si se marca "hecho" sin ella, la API pone la de hoy).
export function limpiarFecha(datos) {
  const fecha_real = datos.estado === "pendiente" ? null : datos.fecha_real;
  return { ...datos, fecha_real, fecha_aproximada: Boolean(fecha_real && datos.fecha_aproximada) };
}

export function estaBloqueado(paso) {
  return paso.bloqueado && ["pendiente", "en_curso"].includes(paso.estado);
}

export function contarHechos(pasos) {
  return pasos.filter((p) => ["hecho", "no_aplica"].includes(p.estado)).length;
}
