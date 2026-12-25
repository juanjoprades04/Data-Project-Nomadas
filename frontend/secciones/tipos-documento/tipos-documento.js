// Sección Tipos de documento (Configuración): el catálogo (CV, título, Garda Vetting…)
// y cuánto tarda en caducar cada uno. Qué paso pide cada tipo se elige en la ficha del paso.
//
// API: GET, POST /tipos-documento · PATCH, DELETE /tipos-documento/{id}

import { api } from "../../js/api.js";
import { avisar } from "../../js/ui/avisos.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import { conCodigo } from "../configuracion/datos.js";
import { borrarConfirmando, cabecera, zona } from "../configuracion/lista.js";

const AYUDA_CODIGO = "Minúsculas, números y _.";

const campos = (alCrear) => [
  {
    nombre: "nombre",
    etiqueta: "Nombre",
    obligatorio: true,
    maxlength: 200,
    ejemplo: "Garda Vetting",
  },
  {
    nombre: "codigo",
    etiqueta: "Código",
    obligatorio: !alCrear,
    maxlength: 50,
    patron: "[a-z0-9_]+",
    ayuda: alCrear ? `${AYUDA_CODIGO} Si lo dejas vacío, sale del nombre.` : AYUDA_CODIGO,
  },
  {
    nombre: "caduca_en_dias",
    etiqueta: "Caduca a los (días)",
    tipo: "numero",
    min: 1,
    max: 36500,
    ayuda: "Días de validez desde que se emite. Vacío si no caduca.",
  },
];

export function montar(contenedor) {
  const { caja, recargar } = zona(async () =>
    tablaDeTipos(await api.get("/tipos-documento"), recargar),
  );
  contenedor.append(
    cabecera(
      { titulo: "Tipos de documento", sub: "Los que se pueden pedir en los pasos." },
      el("button", { class: "btn primario", onclick: () => crear(recargar) }, "+ Nuevo tipo"),
    ),
    caja,
  );
  recargar();
}

function tablaDeTipos(tipos, recargar) {
  return tabla({
    filas: tipos,
    vacio: "Todavía no hay tipos de documento. Crea el primero con «Nuevo tipo».",
    columnas: [
      { titulo: "Nombre", valor: (t) => t.nombre, ordenar: (t) => t.nombre },
      { titulo: "Código", valor: (t) => t.codigo, ordenar: (t) => t.codigo },
      {
        titulo: "Caducidad",
        valor: (t) => (t.caduca_en_dias ? `${t.caduca_en_dias} días` : "No caduca"),
        ordenar: (t) => t.caduca_en_dias,
      },
      {
        titulo: "Pasos que lo piden",
        valor: (t) => t.pasos_que_lo_piden,
        clase: "num",
        ordenar: (t) => t.pasos_que_lo_piden,
      },
      { titulo: "Subidos", valor: (t) => t.subidos, clase: "num", ordenar: (t) => t.subidos },
      { titulo: "", valor: (t) => acciones(t, recargar), clase: "acciones-fila" },
    ],
  });
}

function acciones(tipo, recargar) {
  const enUso = tipo.pasos_que_lo_piden > 0 || tipo.subidos > 0;
  return el(
    "div",
    { class: "acciones-fila" },
    el("button", { class: "btn pequeno", onclick: () => editar(tipo, recargar) }, "Editar"),
    el(
      "button",
      {
        class: "btn pequeno",
        disabled: enUso,
        title: enUso ? "Lo pide algún paso o ya hay ficheros subidos" : null,
        onclick: async () => {
          const borrado = await borrarConfirmando({
            titulo: `¿Borrar ${tipo.nombre}?`,
            mensaje: "No se puede deshacer.",
            accion: () => api.borrar(`/tipos-documento/${tipo.id}`),
            hecho: `${tipo.nombre} borrado`,
          });
          if (borrado) recargar();
        },
      },
      "Borrar",
    ),
  );
}

async function crear(recargar) {
  const creado = await formularioEnDialogo({
    titulo: "Nuevo tipo de documento",
    campos: campos(true),
    enviar: "Crear tipo",
    alEnviar: (datos) => api.post("/tipos-documento", conCodigo(datos)),
  });
  if (creado) {
    avisar(`${creado.nombre} creado`);
    recargar();
  }
}

async function editar(tipo, recargar) {
  const guardado = await formularioEnDialogo({
    titulo: `Editar ${tipo.nombre}`,
    campos: campos(false),
    valores: tipo,
    alEnviar: (_, cambios) =>
      Object.keys(cambios).length ? api.patch(`/tipos-documento/${tipo.id}`, cambios) : tipo,
  });
  if (guardado) {
    avisar("Cambios guardados");
    recargar();
  }
}
