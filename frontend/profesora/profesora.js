// Vista de la profesora (#/mi). Lo único que ve una profe al entrar: su recorrido,
// sus recursos y sus documentos.
//
// PROVISIONAL: de momento solo saluda, para que una profe que entra no acabe en la
// pantalla de gestión. Pablo la sustituye por la vista de verdad; la API que usará
// (/mi/...) llega en la rama feat/api-profesora.
//
// Funciona como una sección más: exporta `montar(contenedor, params)` y la ruta va en
// js/rutas.js con `paraProfe: true`. Si hace falta más de una página (#/mi/documentos…),
// se añade una línea por página con `paraProfe: true`.

import { usuario } from "../js/sesion.js";
import { el } from "../js/ui/dom.js";

export async function montar(contenedor) {
  const yo = await usuario();
  contenedor.append(
    el(
      "div",
      { class: "cabecera" },
      el(
        "div",
        {},
        el("h1", {}, `Hola, ${yo?.nombre ?? ""}`.trim()),
        el("p", { class: "sub" }, "Aquí verás tu recorrido, tus recursos y tus documentos."),
      ),
    ),
    el("p", {}, "Estamos preparando esta página. Vuelve a entrar en unos días."),
  );
}
