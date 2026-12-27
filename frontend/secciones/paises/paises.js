// Sección Países (Configuración): a qué países se lleva a las profes.
//
// Es la sección de ejemplo: las demás siguen el mismo patrón.
//   1. montar() pinta la cabecera y carga los datos de la API.
//   2. La tabla se vuelve a pintar entera cada vez que algo cambia (recargar()).
//   3. Crear y editar usan formularioEnDialogo; borrar pide confirmación.
//   4. Los errores de la API se enseñan con avisarError (ya vienen en castellano).
//   5. Solo la administradora ve los botones de cambiar (esAdmin); la orientadora la
//      ve en modo lectura. Es comodidad: la API responde 403 aunque los fuerce.
//
// API: GET /paises · POST /paises · PATCH /paises/{codigo} · DELETE /paises/{codigo}

import { api } from "../../js/api.js";
import { esAdmin, usuario } from "../../js/sesion.js";
import { avisar, avisarError } from "../../js/ui/avisos.js";
import { chip } from "../../js/ui/chips.js";
import { confirmar } from "../../js/ui/confirmar.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";

const CAMPOS = [
  {
    nombre: "codigo",
    etiqueta: "Código",
    obligatorio: true,
    maxlength: 2,
    patron: "[A-Za-z]{2}",
    ejemplo: "FI",
    ayuda: "Código ISO de 2 letras. No se puede cambiar después.",
  },
  { nombre: "nombre", etiqueta: "Nombre", obligatorio: true, maxlength: 100, ejemplo: "Finlandia" },
];

export async function montar(contenedor) {
  const puedeCambiar = esAdmin(await usuario());
  const lista = el("div", {}, el("p", { class: "sub" }, "Cargando…"));
  contenedor.append(
    el(
      "div",
      { class: "cabecera" },
      el(
        "div",
        {},
        el("h1", {}, "Países"),
        el("p", { class: "sub" }, "A dónde se lleva a las profes. Cada uno tiene sus programas."),
      ),
      puedeCambiar &&
        el("button", { class: "btn primario", onclick: () => crear(recargar) }, "+ Nuevo país"),
    ),
    lista,
  );

  async function recargar() {
    try {
      const paises = await api.get("/paises");
      lista.replaceChildren(tablaDePaises(paises, puedeCambiar, recargar));
    } catch (error) {
      lista.replaceChildren(
        el("p", { class: "error-form" }, error.message),
        el("button", { class: "btn", onclick: recargar }, "Reintentar"),
      );
    }
  }

  recargar();
}

function tablaDePaises(paises, puedeCambiar, recargar) {
  return tabla({
    filas: paises,
    vacio: puedeCambiar
      ? "Todavía no hay países. Crea el primero con «Nuevo país»."
      : "Todavía no hay países.",
    columnas: [
      { titulo: "Código", valor: (p) => p.codigo, ordenar: (p) => p.codigo },
      { titulo: "Nombre", valor: (p) => p.nombre, ordenar: (p) => p.nombre },
      { titulo: "Programas", valor: (p) => p.programas, clase: "num", ordenar: (p) => p.programas },
      { titulo: "Estado", valor: (p) => chip(p.activo, p.activo ? "Activo" : "Desactivado") },
      puedeCambiar && { titulo: "", valor: (p) => acciones(p, recargar), clase: "acciones-fila" },
    ].filter(Boolean),
  });
}

function acciones(pais, recargar) {
  const tieneProgramas = pais.programas > 0;
  return el(
    "div",
    { class: "acciones-fila" },
    el("button", { class: "btn pequeno", onclick: () => editar(pais, recargar) }, "Editar"),
    el(
      "button",
      { class: "btn pequeno", onclick: () => cambiarActivo(pais, recargar) },
      pais.activo ? "Desactivar" : "Activar",
    ),
    el(
      "button",
      {
        class: "btn pequeno",
        disabled: tieneProgramas,
        title: tieneProgramas ? "Tiene programas: desactívalo en lugar de borrarlo" : null,
        onclick: () => borrarPais(pais, recargar),
      },
      "Borrar",
    ),
  );
}

async function crear(recargar) {
  const creado = await formularioEnDialogo({
    titulo: "Nuevo país",
    campos: CAMPOS,
    enviar: "Crear país",
    alEnviar: (datos) => api.post("/paises", datos),
  });
  if (creado) {
    avisar(`${creado.nombre} creado`);
    recargar();
  }
}

async function editar(pais, recargar) {
  const campos = [
    { ...CAMPOS[0], soloLectura: true, ayuda: null },
    CAMPOS[1],
    { nombre: "activo", etiqueta: "Activo (se pueden crear programas en él)", tipo: "casilla" },
  ];
  const guardado = await formularioEnDialogo({
    titulo: `Editar ${pais.nombre}`,
    campos,
    valores: pais,
    alEnviar: (_, cambios) =>
      Object.keys(cambios).length ? api.patch(`/paises/${pais.codigo}`, cambios) : pais,
  });
  if (guardado) {
    avisar("Cambios guardados");
    recargar();
  }
}

async function cambiarActivo(pais, recargar) {
  try {
    await api.patch(`/paises/${pais.codigo}`, { activo: !pais.activo });
    avisar(pais.activo ? `${pais.nombre} desactivado` : `${pais.nombre} activado`);
    recargar();
  } catch (error) {
    avisarError(error);
  }
}

async function borrarPais(pais, recargar) {
  const seguro = await confirmar({
    titulo: `¿Borrar ${pais.nombre}?`,
    mensaje: "No se puede deshacer.",
    aceptar: "Borrar",
    peligro: true,
  });
  if (!seguro) return;
  try {
    await api.borrar(`/paises/${pais.codigo}`);
    avisar(`${pais.nombre} borrado`);
    recargar();
  } catch (error) {
    avisarError(error);
  }
}
