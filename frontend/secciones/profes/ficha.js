// Ficha de una profe. De momento, solo la cabecera: sus apartados (seguimiento, datos,
// documentos…) se añaden en los siguientes PR.
//
// API: GET /profes/{id}

import { api } from "../../js/api.js";
import { chip } from "../../js/ui/chips.js";
import { el } from "../../js/ui/dom.js";

export async function montar(contenedor, params) {
  const volver = el("p", {}, el("a", { href: "#/profes" }, "← Todas las profes"));
  let profe;
  try {
    profe = await api.get(`/profes/${encodeURIComponent(params.id)}`);
  } catch (error) {
    contenedor.append(volver, el("p", { class: "error-form" }, error.message));
    return;
  }
  contenedor.append(
    volver,
    el(
      "div",
      { class: "cabecera" },
      el(
        "div",
        {},
        el("h1", {}, profe.codigo),
        el("p", { class: "sub" }, `${profe.programa_nombre} · alta el ${fecha(profe.fecha_alta)}`),
      ),
      chip(profe.estado),
    ),
    el("p", { class: "sub" }, "El seguimiento y los datos de la profe estarán aquí."),
  );
}

// "2026-12-30" -> "30/12/2026", sin pasar por Date (que podría cambiar de día).
function fecha(iso) {
  return iso ? iso.split("-").reverse().join("/") : "—";
}
