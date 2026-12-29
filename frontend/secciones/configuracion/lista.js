// Lo que repiten las secciones de Configuración: cabecera, carga de datos y borrado.

import { avisar, avisarError } from "../../js/ui/avisos.js";
import { confirmar } from "../../js/ui/confirmar.js";
import { el } from "../../js/ui/dom.js";

// Título (y subtítulo) a la izquierda; filtros y botones a la derecha.
export function cabecera({ titulo, sub, nivel = "h1" }, ...acciones) {
  return el(
    "div",
    { class: "cabecera" },
    el("div", {}, el(nivel, {}, titulo), sub && el("p", { class: "sub" }, sub)),
    acciones.length > 0 && el("div", { class: "acciones-fila" }, acciones),
  );
}

// Un hueco que se rellena con lo que devuelve `cargar` (uno o varios elementos).
// `recargar()` lo vuelve a pedir y a pintar; si falla, enseña el error y «Reintentar».
//
//   const { caja, recargar } = zona(async () => tabla({ filas: await api.get("/x"), … }));
export function zona(cargar) {
  const caja = el("div", {}, el("p", { class: "sub" }, "Cargando…"));
  let ultima = 0;

  async function recargar() {
    const esta = ++ultima;
    let contenido;
    try {
      contenido = [await cargar()].flat();
    } catch (error) {
      contenido = [
        el("p", { class: "error-form" }, error.message),
        el("button", { class: "btn", onclick: recargar }, "Reintentar"),
      ];
    }
    // Si mientras tanto se ha pedido otra carga (p. ej. otro filtro), esta ya no vale.
    if (esta === ultima) caja.replaceChildren(...contenido);
  }

  return { caja, recargar };
}

// Llama a la API y avisa del resultado. Devuelve si ha ido bien.
export async function hacer(accion, mensaje) {
  try {
    await accion();
    avisar(mensaje);
    return true;
  } catch (error) {
    avisarError(error);
    return false;
  }
}

// Pide confirmación y, si se acepta, hace el borrado. Devuelve si se ha borrado.
export async function borrarConfirmando({ titulo, mensaje, aceptar = "Borrar", accion, hecho }) {
  if (!(await confirmar({ titulo, mensaje, aceptar, peligro: true }))) return false;
  return hacer(accion, hecho);
}

// Desplegable para filtrar una lista. `opciones`: [{ valor, texto }].
export function filtro({ etiqueta, opciones, valor = "", alCambiar }) {
  return el(
    "div",
    { class: "campo" },
    el(
      "select",
      { "aria-label": etiqueta, onchange: (evento) => alCambiar(evento.target.value) },
      opciones.map((o) =>
        el("option", { value: String(o.valor), selected: String(o.valor) === valor }, o.texto),
      ),
    ),
  );
}
