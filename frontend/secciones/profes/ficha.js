// Ficha de una profe: la cabecera y sus apartados, cada uno en su fichero. El apartado
// va en la URL (#/profes/{id}?apartado=datos): "atrás" y recargar la página funcionan.
//
// API: GET /profes/{id} (y lo que pida cada apartado)

import { api } from "../../js/api.js";
import { chip } from "../../js/ui/chips.js";
import { el } from "../../js/ui/dom.js";
import { datos } from "./datos.js";
import { documentos } from "./documentos.js";
import { fecha } from "./fechas.js";
import { recursos } from "./recursos.js";
import { seguimiento } from "./seguimiento.js";

// Cada apartado es una función async (profe, recargar) que devuelve lo que se pinta.
const APARTADOS = {
  seguimiento: { titulo: "Seguimiento", pintar: seguimiento },
  datos: { titulo: "Datos", pintar: datos },
  documentos: { titulo: "Documentos", pintar: documentos },
  recursos: { titulo: "Recursos", pintar: recursos },
};

export async function montar(contenedor, params) {
  const actual = Object.hasOwn(APARTADOS, params.apartado) ? params.apartado : "seguimiento";
  const caja = el("div", {}, el("p", { class: "sub" }, "Cargando…"));
  contenedor.append(el("p", {}, el("a", { href: "#/profes" }, "← Todas las profes")), caja);

  // Se vuelve a pedir todo después de guardar algo.
  async function recargar() {
    try {
      const profe = await api.get(`/profes/${encodeURIComponent(params.id)}`);
      const apartado = await APARTADOS[actual].pintar(profe, recargar);
      caja.replaceChildren(cabecera(profe), menu(profe, actual), apartado);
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

function menu(profe, actual) {
  return el(
    "nav",
    {
      "aria-label": "Apartados de la ficha",
      style: "display: flex; flex-wrap: wrap; gap: .5rem; margin-bottom: 1.2rem;",
    },
    Object.entries(APARTADOS).map(([clave, { titulo }]) =>
      el(
        "a",
        {
          class: clave === actual ? "btn primario" : "btn",
          style: "text-decoration: none;",
          href: `#/profes/${profe.id}?apartado=${clave}`,
          "aria-current": clave === actual ? "page" : null,
        },
        titulo,
      ),
    ),
  );
}
