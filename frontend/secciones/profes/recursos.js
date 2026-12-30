// Ficha de la profe · Recursos: los vídeos, documentos y enlaces que ve. Unos le salen
// solos por el paso en el que está; otros se los asigna el equipo a mano, con una nota.
//
// API: GET /profes/{id}/recursos · PUT y DELETE /profes/{id}/recursos/{recurso} ·
//      GET /recursos (para elegir cuál asignar)

import { api } from "../../js/api.js";
import { avisar, avisarError } from "../../js/ui/avisos.js";
import { confirmar } from "../../js/ui/confirmar.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import { fechaYHora } from "./fechas.js";
import { asignables } from "./opciones.js";

const TIPOS = { video: "Vídeo", documento: "Documento", enlace: "Enlace" };

const CAMPO_NOTA = {
  nombre: "nota",
  etiqueta: "Nota para la profe",
  tipo: "area",
  maxlength: 1000,
  ejemplo: "Míratelo antes de la entrevista",
};

export async function recursos(profe, recargar) {
  const lista = await api.get(`/profes/${profe.id}/recursos`);
  return el(
    "section",
    {},
    el(
      "div",
      { class: "cabecera", style: "align-items: center; margin-bottom: .7rem;" },
      el(
        "div",
        {},
        el("h2", {}, "Recursos"),
        el("p", { class: "sub" }, "Los de su paso actual salen solos; los demás se asignan a mano."),
      ),
      el(
        "button",
        { class: "btn primario", onclick: () => asignar(profe, lista, recargar) },
        "+ Asignar recurso",
      ),
    ),
    tablaDeRecursos(profe, lista, recargar),
  );
}

function tablaDeRecursos(profe, lista, recargar) {
  return tabla({
    filas: lista,
    vacio: "No tiene recursos: su paso no tiene ninguno y no se le ha asignado nada.",
    columnas: [
      {
        titulo: "Recurso",
        valor: (r) => el("a", { href: r.url, target: "_blank", rel: "noopener noreferrer" }, r.titulo),
      },
      { titulo: "Tipo", valor: (r) => TIPOS[r.tipo] ?? r.tipo },
      {
        titulo: "Por qué lo ve",
        valor: (r) =>
          r.origen === "asignado"
            ? el("span", { class: "chip chip-info" }, "Asignado a mano")
            : el("span", { class: "chip chip-neutro" }, "Es de su paso"),
      },
      { titulo: "Nota", valor: (r) => r.nota },
      {
        titulo: "Asignado",
        valor: (r) =>
          r.asignado_en &&
          [fechaYHora(r.asignado_en), r.asignado_por].filter(Boolean).join(" · "),
      },
      {
        titulo: "",
        clase: "acciones-fila",
        // Los de su paso se cambian en Configuración, no aquí.
        valor: (r) => (r.origen === "asignado" ? acciones(profe, r, recargar) : el("span")),
      },
    ],
  });
}

function acciones(profe, recurso, recargar) {
  return el(
    "div",
    { class: "acciones-fila" },
    el(
      "button",
      {
        class: "btn pequeno",
        "aria-label": `Editar la nota de ${recurso.titulo}`,
        onclick: () => editarNota(profe, recurso, recargar),
      },
      "Editar nota",
    ),
    el(
      "button",
      {
        class: "btn pequeno",
        "aria-label": `Quitar ${recurso.titulo}`,
        onclick: () => quitar(profe, recurso, recargar),
      },
      "Quitar",
    ),
  );
}

async function asignar(profe, lista, recargar) {
  let disponibles;
  try {
    disponibles = asignables(await api.get("/recursos"), lista, profe.programa_id);
  } catch (error) {
    avisarError(error);
    return;
  }
  if (!disponibles.length) {
    avisar("No quedan recursos por asignar: se crean en Configuración");
    return;
  }
  const guardado = await formularioEnDialogo({
    titulo: `Asignar recurso a ${profe.codigo}`,
    campos: [
      {
        nombre: "recurso_id",
        etiqueta: "Recurso",
        tipo: "seleccion",
        numerico: true,
        obligatorio: true,
        opciones: [
          { valor: "", texto: "Elige…" },
          ...disponibles.map((r) => ({
            valor: r.id,
            texto: `${r.titulo} (${r.paso ?? "general"})`,
          })),
        ],
        ayuda: "Los generales y los de los pasos de su programa.",
      },
      CAMPO_NOTA,
    ],
    enviar: "Asignar",
    alEnviar: ({ recurso_id, nota }) =>
      api.put(`/profes/${profe.id}/recursos/${recurso_id}`, { nota }),
  });
  if (guardado) {
    avisar("Recurso asignado");
    recargar();
  }
}

async function editarNota(profe, recurso, recargar) {
  const guardado = await formularioEnDialogo({
    titulo: `Nota de «${recurso.titulo}»`,
    campos: [CAMPO_NOTA],
    valores: recurso,
    alEnviar: ({ nota }) => api.put(`/profes/${profe.id}/recursos/${recurso.id}`, { nota }),
  });
  if (guardado) {
    avisar("Nota guardada");
    recargar();
  }
}

async function quitar(profe, recurso, recargar) {
  const seguro = await confirmar({
    titulo: `¿Quitar «${recurso.titulo}»?`,
    mensaje:
      "Se quita la asignación y su nota; el recurso no se borra. Si es de su paso " +
      "actual, lo seguirá viendo.",
    aceptar: "Quitar",
    peligro: true,
  });
  if (!seguro) return;
  try {
    await api.borrar(`/profes/${profe.id}/recursos/${recurso.id}`);
    avisar(`«${recurso.titulo}»: asignación quitada`);
    recargar();
  } catch (error) {
    avisarError(error);
  }
}
