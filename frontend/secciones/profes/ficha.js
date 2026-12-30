// Ficha de una profe: la cabecera y sus apartados, cada uno en su fichero. De momento,
// el seguimiento; los datos, documentos y recursos se añaden en los siguientes PR.
//
// API: GET /profes/{id} · GET /profes/{id}/eventos

import { api } from "../../js/api.js";
import { chip } from "../../js/ui/chips.js";
import { el } from "../../js/ui/dom.js";
import { fecha } from "./fechas.js";
import { seguimiento } from "./seguimiento.js";

export async function montar(contenedor, params) {
  const ruta = `/profes/${encodeURIComponent(params.id)}`;
  const caja = el("div", {}, el("p", { class: "sub" }, "Cargando…"));
  contenedor.append(el("p", {}, el("a", { href: "#/profes" }, "← Todas las profes")), caja);

  async function recargar() {
    try {
      const [profe, eventos] = await Promise.all([api.get(ruta), api.get(`${ruta}/eventos`)]);
      caja.replaceChildren(cabecera(profe), seguimiento(profe, eventos, recargar));
    } catch (error) {
      caja.replaceChildren(
        el("p", { class: "error-form" }, error.message),
        el("button", { class: "btn", onclick: recargar }, "Reintentar"),
      );
    }
  }

  await recargar();
}

function cabecera(profe) {
  return el(
    "div",
    { class: "cabecera" },
    el(
      "div",
      {},
      el("h1", {}, profe.codigo),
      el("p", { class: "sub" }, `${profe.programa_nombre} · alta el ${fecha(profe.fecha_alta)}`),
    ),
    chip(profe.estado),
  );
}
