// Los filtros del listado de profes, sin nada de pantalla: así se prueban en Node
// (tests/profes.test.js).
//
// País, programa y estado los filtra la API (GET /profes?pais=&programa_id=&estado=).
// El ritmo y el buscador, que la API no tiene, se aplican aquí sobre lo que devuelve.

export const FILTROS = ["pais", "programa_id", "estado", "ritmo", "buscar"];

// De más a menos urgente: al ordenar por ritmo, las paradas salen primero.
const URGENCIA = { parado: 0, mas_lento: 1, normal: 2, sin_referencia: 3 };

export function urgencia(profe) {
  return URGENCIA[profe.ritmo] ?? null; // null (sin ritmo) queda siempre al final
}

// "Crèche" y "creche" se encuentran igual.
function sinTildes(texto) {
  return String(texto ?? "")
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "")
    .toLowerCase();
}

export function filtrar(profes, { ritmo = "", buscar = "" } = {}) {
  const buscado = sinTildes(buscar).trim();
  return profes.filter(
    (p) =>
      (!ritmo || p.ritmo === ritmo) &&
      (!buscado || [p.codigo, p.programa_nombre, p.paso].some((t) => sinTildes(t).includes(buscado))),
  );
}

// La URL del listado con los filtros puestos: al volver de una ficha siguen ahí.
export function urlListado(filtros) {
  const puestos = FILTROS.filter((f) => filtros[f]).map((f) => [f, filtros[f]]);
  return puestos.length ? `#/profes?${new URLSearchParams(puestos)}` : "#/profes";
}
