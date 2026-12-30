// Opciones de los desplegables que comparten el listado, el alta y la ficha.

export const ESTADOS_PROFE = [
  { valor: "activa", texto: "Activa" },
  { valor: "pausada", texto: "Pausada" },
  { valor: "finalizada", texto: "Finalizada" },
  { valor: "abandono", texto: "Abandono" },
];

// { IE: "Irlanda", … }
export function nombresDePais(paises) {
  return Object.fromEntries(paises.map((p) => [p.codigo, p.nombre]));
}

// Con programas de varios países, "Primaria" a secas no diría de cuál es.
export function opcionesDePrograma(programas, nombrePais) {
  const variosPaises = new Set(programas.map((g) => g.pais)).size > 1;
  return programas.map((g) => ({
    valor: g.id,
    texto: variosPaises ? `${g.nombre} (${nombrePais[g.pais] ?? g.pais})` : g.nombre,
  }));
}

// Lo que se puede elegir: lo activo y, aunque se haya desactivado después, lo que la
// profe ya tiene (si no, al guardar otra cosa se le cambiaría sin querer).
export function elegibles(lista, idActual) {
  return lista.filter((x) => x.activo || x.id === idActual);
}

// Recursos que se le pueden asignar a mano: los generales y los de su programa, menos
// los que ya tiene asignados. Uno de su paso sí se puede: así se le añade una nota.
export function asignables(recursos, losDeLaProfe, programaId) {
  const yaAsignados = new Set(
    losDeLaProfe.filter((r) => r.origen === "asignado").map((r) => r.id),
  );
  return recursos.filter(
    (r) => !yaAsignados.has(r.id) && (r.programa_id === null || r.programa_id === programaId),
  );
}
