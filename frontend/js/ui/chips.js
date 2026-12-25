// Etiquetas de color para los estados que devuelve la API.
//
//   chip("pausada")              -> "Pausada" en naranja
//   chip("invitacion_caducada")  -> "Invitación caducada" en rojo
//   chip(true, "Activo")         -> para booleanos, con el texto que se quiera
//
// Un estado nuevo que no esté aquí sale en gris con su nombre legible: no rompe nada.

import { el } from "./dom.js";

// ok = va bien · aviso = hay que mirarlo · error = algo va mal · info = en marcha
const TONOS = {
  // profe
  activa: "ok",
  pausada: "aviso",
  finalizada: "neutro",
  abandono: "error",
  // pasos
  hecho: "ok",
  en_curso: "info",
  pendiente: "neutro",
  no_aplica: "neutro",
  // ritmo
  normal: "ok",
  mas_lento: "aviso",
  parado: "error",
  sin_referencia: "neutro",
  // documentos
  subido: "info",
  en_revision: "aviso",
  aprobado: "ok",
  rechazado: "error",
  // acceso ("activa" ya está arriba, con el mismo color)
  invitada: "aviso",
  invitacion_caducada: "error",
  sin_invitar: "neutro",
};

const TEXTOS = {
  en_curso: "En curso",
  no_aplica: "No aplica",
  mas_lento: "Más lento",
  sin_referencia: "Sin referencia",
  en_revision: "En revisión",
  invitacion_caducada: "Invitación caducada",
  sin_invitar: "Sin invitar",
};

// "en_curso" -> "En curso" para lo que no está en TEXTOS.
function legible(estado) {
  const texto = String(estado).replaceAll("_", " ").toLowerCase();
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}

export function chip(estado, texto = null) {
  if (typeof estado === "boolean") {
    return etiqueta(estado ? "ok" : "neutro", texto ?? (estado ? "Sí" : "No"));
  }
  if (estado === null || estado === undefined) return etiqueta("neutro", texto ?? "—");
  return etiqueta(TONOS[estado] ?? "neutro", texto ?? TEXTOS[estado] ?? legible(estado));
}

function etiqueta(tono, texto) {
  return el("span", { class: `chip chip-${tono}` }, texto);
}
