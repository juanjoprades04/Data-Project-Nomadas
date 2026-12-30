// Fechas de la sección Profes. La API las da y las recibe como "AAAA-MM-DD".

// "2026-12-30" -> "30/12/2026", sin pasar por Date (que podría cambiar de día).
export function fecha(iso) {
  return iso ? iso.split("-").reverse().join("/") : "—";
}

// "2026-12-30T09:15:00Z" -> "30/12/2026, 10:15", en la hora de quien lo mira.
export function fechaYHora(iso) {
  return new Date(iso).toLocaleString("es-ES", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// Hoy, aquí, en AAAA-MM-DD (toISOString daría la de Londres: de noche, ayer).
export function hoy() {
  return new Date().toLocaleDateString("sv-SE");
}
