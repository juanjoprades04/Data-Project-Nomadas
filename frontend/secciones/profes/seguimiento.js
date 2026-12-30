// Ficha de la profe · Seguimiento: sus pasos, registrar uno, el historial y corregirlo.
//
// API: GET y POST /profes/{id}/eventos · POST /profes/{id}/eventos/{evento}/correccion
// (los pasos vienen con la profe, que la carga ficha.js)

import { api } from "../../js/api.js";
import { avisar } from "../../js/ui/avisos.js";
import { chip } from "../../js/ui/chips.js";
import { confirmar } from "../../js/ui/confirmar.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import {
  contarHechos,
  estaBloqueado,
  idsCorregidos,
  limpiarFecha,
  siguienteEstado,
  ultimosPorPaso,
} from "./eventos.js";
import { fecha, fechaYHora, hoy } from "./fechas.js";

const RESPONSABLES = {
  profe: "Profe",
  equipo: "Equipo",
  profe_y_equipo: "Profe y equipo",
  externo: "Externo",
};
// Quién lo apuntó, cuando el evento no lleva el nombre de nadie del equipo.
const ORIGENES = { profe: "La profe", equipo: "Equipo", importacion: "Importado" };

const ESTADOS = [
  { valor: "pendiente", texto: "Pendiente" },
  { valor: "en_curso", texto: "En curso" },
  { valor: "hecho", texto: "Hecho" },
  { valor: "no_aplica", texto: "No aplica" },
];

// `recargar` vuelve a pedir y pintar la ficha: se llama después de guardar algo.
export async function seguimiento(profe, recargar) {
  const eventos = await api.get(`/profes/${profe.id}/eventos`);
  const ultimos = ultimosPorPaso(eventos);
  return el(
    "section",
    {},
    el(
      "p",
      { class: "sub" },
      `${contarHechos(profe.pasos)} de ${profe.pasos.length} pasos completados.`,
    ),
    el("h3", {}, "Pasos"),
    tablaDePasos(profe, ultimos, recargar),
    el("h3", {}, "Historial"),
    el(
      "p",
      { class: "sub", style: "margin-bottom: .6rem;" },
      "Nada se edita ni se borra: una corrección se añade y el evento original se queda.",
    ),
    tablaDeEventos(profe, eventos, ultimos, recargar),
  );
}

function tablaDePasos(profe, ultimos, recargar) {
  return tabla({
    filas: profe.pasos,
    vacio: "Este programa todavía no tiene pasos.",
    columnas: [
      { titulo: "Nº", valor: (p) => p.orden, clase: "num" },
      { titulo: "Paso", valor: (p) => p.nombre },
      {
        titulo: "Depende de",
        valor: (p) => p.depende_de_externo ?? RESPONSABLES[p.responsable] ?? p.responsable,
      },
      { titulo: "Estado", valor: estadoDelPaso },
      {
        titulo: "Fecha",
        valor: (p) => fechaDelEvento(ultimos[p.id]),
      },
      {
        titulo: "",
        clase: "acciones-fila",
        valor: (p) =>
          el(
            "button",
            {
              class: "btn pequeno",
              "aria-label": `Registrar ${p.nombre}`,
              onclick: () => registrar(profe, p, recargar),
            },
            "Registrar",
          ),
      },
    ],
  });
}

function estadoDelPaso(paso) {
  const etiqueta = chip(paso.estado);
  if (!estaBloqueado(paso)) return etiqueta;
  return el(
    "span",
    { style: "display: inline-flex; flex-wrap: wrap; gap: .35rem;" },
    etiqueta,
    el("span", { class: "chip chip-aviso", title: porQueBloqueado(paso) }, "Bloqueado"),
  );
}

// `faltan` (los nombres de los pasos que faltan) llega con la API de la vista de la
// profesora; hasta entonces, el texto es general.
function porQueBloqueado(paso) {
  return paso.faltan?.length
    ? `Falta terminar: ${paso.faltan.join(", ")}`
    : "Falta terminar un paso anterior";
}

function fechaDelEvento(evento) {
  if (!evento?.fecha_real) return null; // la tabla pone "—"
  return evento.fecha_aproximada ? `${fecha(evento.fecha_real)} (aprox.)` : fecha(evento.fecha_real);
}

function tablaDeEventos(profe, eventos, ultimos, recargar) {
  const corregidos = idsCorregidos(eventos);
  return tabla({
    filas: eventos,
    vacio: "Todavía no se ha registrado ningún paso.",
    columnas: [
      { titulo: "Evento", valor: (e) => `#${e.id}` },
      { titulo: "Paso", valor: (e) => e.paso },
      {
        titulo: "Estado",
        valor: (e) =>
          el(
            "span",
            { style: "display: inline-flex; flex-wrap: wrap; gap: .35rem;" },
            chip(e.estado),
            corregidos.has(e.id) && el("span", { class: "chip chip-neutro" }, "Corregido"),
          ),
      },
      { titulo: "Fecha", valor: fechaDelEvento },
      {
        titulo: "Apuntado",
        valor: (e) =>
          `${fechaYHora(e.fecha_registro)} · ${e.registrado_por ?? ORIGENES[e.origen] ?? e.origen}`,
      },
      { titulo: "Nota", valor: (e) => e.nota },
      {
        titulo: "",
        clase: "acciones-fila",
        // Solo el último de cada paso: la corrección pasa a ser el estado del paso, y la
        // de un evento antiguo desharía lo que se apuntó después.
        valor: (e) =>
          ultimos[e.paso_id] === e
            ? el(
                "button",
                {
                  class: "btn pequeno",
                  "aria-label": `Corregir el evento ${e.id}, ${e.paso}`,
                  onclick: () => corregir(profe, e, recargar),
                },
                "Corregir",
              )
            : el("span"),
      },
    ],
  });
}

function camposDeEvento() {
  return [
    {
      nombre: "estado",
      etiqueta: "Estado",
      tipo: "seleccion",
      obligatorio: true,
      opciones: ESTADOS,
    },
    {
      nombre: "fecha_real",
      etiqueta: "Fecha real",
      tipo: "fecha",
      max: hoy(),
      ayuda: "El día que pasó de verdad. Si marcas «Hecho» y la dejas vacía, se apunta hoy.",
    },
    { nombre: "fecha_aproximada", etiqueta: "La fecha es aproximada", tipo: "casilla" },
  ];
}

async function registrar(profe, paso, recargar) {
  // La base de datos lo permite (a veces los pasos ocurren en otro orden), pero que no
  // sea por despiste.
  if (estaBloqueado(paso)) {
    const seguir = await confirmar({
      titulo: `«${paso.nombre}» está bloqueado`,
      mensaje: `${porQueBloqueado(paso)}. ¿Registrarlo de todas formas?`,
      aceptar: "Registrar igualmente",
    });
    if (!seguir) return;
  }
  const guardado = await formularioEnDialogo({
    titulo: `Registrar: ${paso.nombre}`,
    campos: [
      ...camposDeEvento(),
      { nombre: "nota", etiqueta: "Nota", tipo: "area", maxlength: 500 },
    ],
    valores: { estado: siguienteEstado(paso.estado), fecha_real: hoy() },
    enviar: "Registrar",
    alEnviar: (datos) =>
      api.post(`/profes/${profe.id}/eventos`, { paso_id: paso.id, ...limpiarFecha(datos) }),
  });
  if (guardado) {
    avisar(`${paso.nombre}: registrado`);
    recargar();
  }
}

async function corregir(profe, evento, recargar) {
  const guardado = await formularioEnDialogo({
    titulo: `Corregir el evento #${evento.id}: ${evento.paso}`,
    campos: [
      ...camposDeEvento(),
      {
        nombre: "motivo",
        etiqueta: "Motivo",
        tipo: "area",
        obligatorio: true,
        maxlength: 400,
        ayuda: "Queda escrito en el historial, junto al evento original.",
      },
    ],
    valores: evento,
    enviar: "Guardar corrección",
    alEnviar: (datos) =>
      api.post(`/profes/${profe.id}/eventos/${evento.id}/correccion`, limpiarFecha(datos)),
  });
  if (guardado) {
    avisar(`Evento #${evento.id} corregido`);
    recargar();
  }
}
