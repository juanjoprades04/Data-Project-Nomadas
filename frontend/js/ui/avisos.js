// Mensajes cortos que aparecen abajo a la derecha y se van solos.
//
//   avisar("País creado");
//   try { … } catch (error) { avisarError(error); }
//
// Los lectores de pantalla los leen (aria-live). Los errores duran más y no se
// quitan solos si el ratón está encima.

import { el } from "./dom.js";

const DURACION = { ok: 3500, info: 5000, error: 8000 };

function contenedor() {
  let caja = document.getElementById("avisos");
  if (!caja) {
    caja = el("div", { id: "avisos", "aria-live": "polite" });
    document.body.append(caja);
  }
  return caja;
}

export function avisar(texto, tipo = "ok") {
  const cerrar = () => aviso.remove();
  const aviso = el(
    "div",
    { class: `aviso aviso-${tipo}`, role: tipo === "error" ? "alert" : "status" },
    el("span", {}, texto),
    el("button", { class: "aviso-cerrar", "aria-label": "Cerrar aviso", onclick: cerrar }, "×"),
  );
  contenedor().append(aviso);

  let temporizador = setTimeout(cerrar, DURACION[tipo] ?? DURACION.info);
  aviso.addEventListener("mouseenter", () => clearTimeout(temporizador));
  aviso.addEventListener("mouseleave", () => (temporizador = setTimeout(cerrar, 2000)));
  return aviso;
}

// Para los catch: enseña el mensaje del ErrorApi (ya viene en castellano).
export function avisarError(error) {
  console.error(error);
  return avisar(error?.message || "Algo ha fallado", "error");
}
