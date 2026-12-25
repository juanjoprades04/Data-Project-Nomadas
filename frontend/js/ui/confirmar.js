// Pregunta antes de algo que no se puede deshacer. Devuelve true si se acepta.
//
//   if (await confirmar({
//     titulo: "¿Borrar Finlandia?",
//     mensaje: "Solo se puede si no tiene programas.",
//     aceptar: "Borrar",
//     peligro: true,
//   })) { … }
//
// Usa el <dialog> del navegador: Escape o "Cancelar" cuentan como no.

import { el } from "./dom.js";

export function confirmar({ titulo, mensaje = "", aceptar = "Aceptar", peligro = false }) {
  return new Promise((resolver) => {
    const dialogo = el(
      "dialog",
      { class: "dialogo" },
      el(
        "form",
        { method: "dialog" },
        el("h2", {}, titulo),
        mensaje && el("p", { class: "sub" }, mensaje),
        el(
          "div",
          { class: "acciones" },
          el("button", { class: "btn", value: "no" }, "Cancelar"),
          el("button", { class: `btn ${peligro ? "peligro" : "primario"}`, value: "si" }, aceptar),
        ),
      ),
    );
    dialogo.addEventListener("close", () => {
      resolver(dialogo.returnValue === "si");
      dialogo.remove();
    });
    document.body.append(dialogo);
    dialogo.showModal();
    dialogo.querySelector("button[value=no]").focus(); // lo seguro, por defecto
  });
}
