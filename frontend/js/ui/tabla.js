// Tabla a partir de una lista de columnas y filas.
//
//   contenedor.append(tabla({
//     columnas: [
//       { titulo: "Código", valor: (p) => p.codigo, ordenar: (p) => p.codigo },
//       { titulo: "Estado", valor: (p) => chip(p.estado) },
//       { titulo: "Días", valor: (p) => p.dias_en_paso, clase: "num",
//         ordenar: (p) => p.dias_en_paso },
//     ],
//     filas: profes,
//     vacio: "No hay profes con estos filtros",
//     alPulsar: (p) => ir(`#/profes/${p.id}`),   // opcional: la fila entera es un enlace
//   }));
//
// `valor` devuelve texto o un elemento (un chip, botones…). Las columnas con `ordenar`
// se ordenan pulsando la cabecera. Con `alPulsar`, la fila se abre con el ratón o con
// Enter desde el teclado.

import { el } from "./dom.js";

export function tabla({ columnas, filas, vacio = "No hay nada todavía", alPulsar = null }) {
  const caja = el("div", { class: "tabla-wrap" });
  let orden = { columna: null, sentido: 1 };

  function pintar() {
    const lista = [...filas];
    if (orden.columna?.ordenar) {
      const clave = orden.columna.ordenar;
      lista.sort((a, b) => comparar(clave(a), clave(b), orden.sentido));
    }
    const cabecera = el("tr", {}, columnas.map((c) => celdaCabecera(c)));
    const cuerpo = lista.map((fila) => filaDe(fila));
    caja.replaceChildren(
      lista.length === 0
        ? el("p", { class: "vacio" }, vacio)
        : el("table", {}, el("thead", {}, cabecera), el("tbody", {}, cuerpo)),
    );
  }

  function celdaCabecera(columna) {
    if (!columna.ordenar) return el("th", { class: columna.clase }, columna.titulo);
    const activa = orden.columna === columna;
    const flecha = activa ? (orden.sentido === 1 ? " ↑" : " ↓") : "";
    return el(
      "th",
      {
        class: columna.clase,
        "aria-sort": activa ? (orden.sentido === 1 ? "ascending" : "descending") : "none",
      },
      el(
        "button",
        {
          class: "ordenar",
          onclick: () => {
            orden = { columna, sentido: activa ? -orden.sentido : 1 };
            pintar();
          },
        },
        columna.titulo + flecha,
      ),
    );
  }

  function filaDe(fila) {
    const celdas = columnas.map((c) => el("td", { class: c.clase }, vacioSiNulo(c.valor(fila))));
    if (!alPulsar) return el("tr", {}, celdas);
    return el(
      "tr",
      {
        class: "pulsable",
        tabindex: "0",
        onclick: (evento) => {
          if (!evento.target.closest("button, a, input, select")) alPulsar(fila);
        },
        onkeydown: (evento) => {
          if (evento.key === "Enter" && evento.target === evento.currentTarget) alPulsar(fila);
        },
      },
      celdas,
    );
  }

  pintar();
  return caja;
}

function vacioSiNulo(valor) {
  return valor === null || valor === undefined || valor === "" ? "—" : valor;
}

// Números como números y textos en orden alfabético español. Los vacíos, al final
// en los dos sentidos.
function comparar(a, b, sentido) {
  const vacio = (v) => v === null || v === undefined || v === "";
  if (vacio(a) || vacio(b)) return vacio(a) - vacio(b);
  if (typeof a === "number" && typeof b === "number") return (a - b) * sentido;
  return String(a).localeCompare(String(b), "es", { numeric: true }) * sentido;
}
