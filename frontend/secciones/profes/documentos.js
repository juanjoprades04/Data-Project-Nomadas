// Ficha de la profe · Documentos: subir, descargar, revisar y borrar sus ficheros.
//
// API: GET y POST /profes/{id}/documentos · GET /profes/{id}/documentos/{doc}/fichero ·
//      PATCH y DELETE /profes/{id}/documentos/{doc} · GET /tipos-documento

import { api } from "../../js/api.js";
import { avisar, avisarError } from "../../js/ui/avisos.js";
import { chip } from "../../js/ui/chips.js";
import { confirmar } from "../../js/ui/confirmar.js";
import { el } from "../../js/ui/dom.js";
import { formulario, formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import { fecha, fechaYHora, hoy } from "./fechas.js";
import { EXTENSIONES, problemaDelFichero, tamano, tipoMime } from "./ficheros.js";

const ESTADOS = [
  { valor: "subido", texto: "Subido (sin revisar)" },
  { valor: "en_revision", texto: "En revisión" },
  { valor: "aprobado", texto: "Aprobado" },
  { valor: "rechazado", texto: "Rechazado" },
];

export async function documentos(profe, recargar) {
  const lista = await api.get(`/profes/${profe.id}/documentos`);
  return el(
    "section",
    {},
    el(
      "div",
      { class: "cabecera", style: "align-items: center; margin-bottom: .7rem;" },
      el("h2", {}, "Documentos"),
      el(
        "button",
        { class: "btn primario", onclick: () => subir(profe, recargar) },
        "+ Subir documento",
      ),
    ),
    tablaDeDocumentos(profe, lista, recargar),
  );
}

function tablaDeDocumentos(profe, lista, recargar) {
  return tabla({
    filas: lista,
    vacio: "Todavía no hay documentos.",
    columnas: [
      {
        titulo: "Documento",
        valor: (d) => conDetalle(d.tipo, `${d.nombre_archivo} · ${tamano(d.tamano_bytes)}`),
      },
      { titulo: "Paso", valor: (d) => d.paso },
      {
        titulo: "Estado",
        valor: (d) =>
          el(
            "span",
            { style: "display: inline-flex; flex-wrap: wrap; gap: .35rem;" },
            chip(d.estado),
            d.caducado && el("span", { class: "chip chip-error" }, "Caducado"),
          ),
      },
      { titulo: "Caduca", valor: (d) => (d.caduca_el ? fecha(d.caduca_el) : null) },
      {
        titulo: "Subido",
        valor: (d) =>
          conDetalle(fechaYHora(d.created_at), d.subido_por_profe ? "Por la profe" : "Por el equipo"),
      },
      {
        titulo: "Revisión",
        valor: (d) =>
          d.revisado_por || d.comentario_revision
            ? conDetalle(d.comentario_revision ?? "—", d.revisado_por)
            : null,
      },
      { titulo: "", clase: "acciones-fila", valor: (d) => acciones(profe, d, recargar) },
    ],
  });
}

// Un dato y, debajo, otro menos importante en gris.
function conDetalle(texto, detalle) {
  return el(
    "div",
    { style: "overflow-wrap: break-word;" },
    texto,
    // Un nombre de fichero largo se parte donde haga falta para no ensanchar la tabla.
    detalle && el("div", { class: "sub", style: "margin: 0; overflow-wrap: anywhere;" }, detalle),
  );
}

function acciones(profe, documento, recargar) {
  const cual = `${documento.tipo}, ${documento.nombre_archivo}`;
  return el(
    "div",
    { class: "acciones-fila" },
    el(
      "a",
      {
        class: "btn pequeno",
        style: "text-decoration: none;",
        href: api.url(`/profes/${profe.id}/documentos/${documento.id}/fichero`),
        download: documento.nombre_archivo,
        "aria-label": `Descargar ${cual}`,
      },
      "Descargar",
    ),
    el(
      "button",
      {
        class: "btn pequeno",
        "aria-label": `Revisar ${cual}`,
        onclick: () => revisar(profe, documento, recargar),
      },
      "Revisar",
    ),
    el(
      "button",
      {
        class: "btn pequeno",
        "aria-label": `Borrar ${cual}`,
        onclick: () => borrar(profe, documento, recargar),
      },
      "Borrar",
    ),
  );
}

function campoPaso(profe, documento = null) {
  const opciones = profe.pasos.map((p) => ({ valor: p.id, texto: p.nombre }));
  // Si cambió de programa después de subirlo, su paso ya no está en la lista: sin esta
  // opción, al guardar otra cosa se le quitaría.
  if (documento?.paso_id && !profe.pasos.some((p) => p.id === documento.paso_id)) {
    opciones.push({ valor: documento.paso_id, texto: `${documento.paso} (otro programa)` });
  }
  return {
    nombre: "paso_id",
    etiqueta: "Paso",
    tipo: "seleccion",
    numerico: true,
    vacio: "Ninguno en concreto",
    opciones,
  };
}

const CAMPO_EMISION = {
  nombre: "fecha_emision",
  etiqueta: "Fecha de emisión",
  tipo: "fecha",
  ayuda: "La que pone en el documento. Sin ella no se sabe cuándo caduca.",
};

// ---------- Subir ----------

async function subir(profe, recargar) {
  let tipos;
  try {
    tipos = await api.get("/tipos-documento");
  } catch (error) {
    avisarError(error);
    return;
  }
  const subido = await dialogoDeSubida(profe, tipos);
  if (subido) {
    avisar(`${subido.tipo}: documento subido`);
    recargar();
  }
}

// El formulario común no tiene campos de fichero: se usa el suyo para los demás datos y
// se le añade este arriba. Devuelve el documento creado, o null si se cancela.
function dialogoDeSubida(profe, tipos) {
  return new Promise((resolver) => {
    let resultado = null;
    const fichero = el("input", {
      type: "file",
      id: "documento-fichero",
      required: true,
      accept: EXTENSIONES.join(","),
      "aria-describedby": "documento-fichero-ayuda",
      // El navegador enseña el problema junto al campo y no deja enviar.
      onchange: () => {
        const elegido = fichero.files[0];
        fichero.setCustomValidity(elegido ? problemaDelFichero(elegido) : "");
        if (elegido) fichero.reportValidity();
      },
    });
    const dialogo = el(
      "dialog",
      { class: "dialogo ancho" },
      el("h2", {}, `Subir documento de ${profe.codigo}`),
    );
    const cerrar = () => dialogo.close();
    const form = formulario({
      campos: [
        {
          nombre: "tipo_documento_id",
          etiqueta: "Tipo de documento",
          tipo: "seleccion",
          obligatorio: true,
          // Sin ninguno elegido de entrada, para no subirlo con el tipo equivocado.
          opciones: [{ valor: "", texto: "Elige…" }, ...tipos.map(opcionDeTipo)],
        },
        campoPaso(profe),
        { ...CAMPO_EMISION, max: hoy() },
      ],
      enviar: "Subir",
      alCancelar: cerrar,
      alEnviar: async (datos) => {
        resultado = await enviarFichero(profe, fichero.files[0], datos);
        cerrar();
      },
    });
    form.querySelector(".campo").before(
      el(
        "div",
        { class: "campo" },
        el("label", { for: fichero.id }, "Fichero *"),
        fichero,
        el(
          "p",
          { class: "ayuda", id: "documento-fichero-ayuda" },
          "PDF, JPG, PNG o Word, de 10 MB como mucho.",
        ),
      ),
    );
    dialogo.append(form);
    dialogo.addEventListener("close", () => {
      dialogo.remove();
      resolver(resultado);
    });
    document.body.append(dialogo);
    dialogo.showModal();
    fichero.focus();
  });
}

function opcionDeTipo(tipo) {
  const caduca = tipo.caduca_en_dias ? ` (caduca a los ${tipo.caduca_en_dias} días)` : "";
  return { valor: tipo.id, texto: tipo.nombre + caduca };
}

async function enviarFichero(profe, fichero, datos) {
  const envio = new FormData();
  // El tipo se pone según la extensión: en un ordenador sin Word, el navegador no sabe
  // cuál es el de un .docx, lo manda vacío y la API lo rechazaría.
  const contenido = fichero.slice(0, fichero.size, tipoMime(fichero.name));
  envio.append("fichero", contenido, fichero.name);
  for (const [clave, valor] of Object.entries(datos)) {
    if (valor !== null) envio.append(clave, valor);
  }
  try {
    return await api.subir(`/profes/${profe.id}/documentos`, envio);
  } catch (error) {
    // Un 413 sin mensaje de la API es del servidor web, que tiene su propio límite.
    if (error.estado === 413 && !error.cuerpo?.detail) {
      error.message = "El servidor no admite un fichero tan grande";
    }
    throw error;
  }
}

// ---------- Revisar y borrar ----------

async function revisar(profe, documento, recargar) {
  const guardado = await formularioEnDialogo({
    titulo: `Revisar: ${documento.tipo}`,
    campos: [
      {
        nombre: "estado",
        etiqueta: "Estado",
        tipo: "seleccion",
        obligatorio: true,
        opciones: ESTADOS,
      },
      {
        nombre: "comentario_revision",
        etiqueta: "Comentario",
        tipo: "area",
        maxlength: 1000,
        ayuda: "Obligatorio si se rechaza: qué hay que corregir.",
      },
      { ...CAMPO_EMISION, max: hoy() },
      campoPaso(profe, documento),
    ],
    valores: documento,
    alEnviar: (datos, cambios) => {
      if (datos.estado === "rechazado" && !datos.comentario_revision) {
        throw new Error("Escribe en el comentario por qué se rechaza");
      }
      if (!Object.keys(cambios).length) return documento;
      return api.patch(`/profes/${profe.id}/documentos/${documento.id}`, cambios);
    },
  });
  if (guardado) {
    avisar(`${documento.tipo}: revisión guardada`);
    recargar();
  }
}

async function borrar(profe, documento, recargar) {
  const seguro = await confirmar({
    titulo: `¿Borrar ${documento.tipo}?`,
    mensaje: `Se borra el fichero ${documento.nombre_archivo} y no se puede recuperar.`,
    aceptar: "Borrar documento",
    peligro: true,
  });
  if (!seguro) return;
  try {
    await api.borrar(`/profes/${profe.id}/documentos/${documento.id}`);
    avisar(`${documento.tipo}: documento borrado`);
    recargar();
  } catch (error) {
    avisarError(error);
  }
}
