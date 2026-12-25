// Ficha de un paso (#/programas/:id/pasos/:paso): qué pasos requiere y qué documentos pide.
//
// API: GET /programas/{id}/pasos · GET /programas/{id}/dependencias
//      POST /pasos/{id}/dependencias · DELETE /pasos/{id}/dependencias/{requiere}
//      GET /pasos/{id}/documentos · PUT, DELETE /pasos/{id}/documentos/{tipo}

import { api } from "../../js/api.js";
import { avisar } from "../../js/ui/avisos.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import { RESPONSABLES, textoDe } from "../configuracion/datos.js";
import { editarPaso } from "../configuracion/formulario-paso.js";
import { borrarConfirmando, cabecera, hacer, zona } from "../configuracion/lista.js";

export async function montar(contenedor, { id, paso: pasoId }) {
  const programa = await api.get(`/programas/${id}`);

  const { caja, recargar } = zona(async () => {
    const [pasos, dependencias, documentos, tipos] = await Promise.all([
      api.get(`/programas/${id}/pasos`),
      api.get(`/programas/${id}/dependencias`),
      api.get(`/pasos/${pasoId}/documentos`),
      api.get("/tipos-documento"),
    ]);
    const paso = pasos.find((p) => String(p.id) === pasoId);
    if (!paso) throw new Error("Este paso no es de este programa");
    return [
      datosDelPaso(paso, recargar),
      bloque(requisitos(paso, pasos, dependencias, recargar)),
      bloque(documentosDelPaso(paso, documentos, tipos, recargar)),
    ];
  });

  contenedor.append(
    el("p", {}, el("a", { href: `#/programas/${id}` }, `← ${programa.nombre}`)),
    caja,
  );
  recargar();
}

const bloque = (contenido) => el("section", { style: "margin-top: 2rem" }, contenido);

function datosDelPaso(paso, recargar) {
  const quien = textoDe(RESPONSABLES, paso.responsable);
  const externo = paso.depende_de_externo && `Depende de: ${paso.depende_de_externo}`;
  const partes = [paso.descripcion, `Lo hace: ${quien}`, externo];
  return cabecera(
    { titulo: paso.nombre, sub: partes.filter(Boolean).join(" · ") },
    el(
      "button",
      {
        class: "btn",
        onclick: async () => {
          if (!(await editarPaso(paso))) return;
          avisar("Cambios guardados");
          recargar();
        },
      },
      "Editar",
    ),
  );
}

// ---------- Pasos que tienen que estar hechos antes ----------

function requisitos(paso, pasos, dependencias, recargar) {
  const suyas = dependencias.filter((d) => d.paso_id === paso.id);
  const loRequieren = dependencias.filter((d) => d.requiere_paso_id === paso.id).map((d) => d.paso);
  const esperan = loRequieren.length ? ` A él lo esperan: ${loRequieren.join(", ")}.` : "";
  const yaPuestos = new Set(suyas.map((d) => d.requiere_paso_id));
  // Se ofrecen todos los demás; si alguno haría un círculo, lo dice la base de datos.
  const candidatos = pasos.filter((p) => p.id !== paso.id && !yaPuestos.has(p.id));

  return [
    cabecera(
      {
        nivel: "h2",
        titulo: "Requiere",
        sub: `Está bloqueado hasta que se hagan estos.${esperan}`,
      },
      el(
        "button",
        {
          class: "btn",
          disabled: candidatos.length === 0,
          onclick: () => anadirRequisito(paso, candidatos, recargar),
        },
        "+ Añadir requisito",
      ),
    ),
    tabla({
      filas: suyas,
      vacio: "No requiere ningún paso: se puede empezar cuando se quiera.",
      columnas: [
        { titulo: "Paso", valor: (d) => d.requiere },
        {
          titulo: "",
          clase: "acciones-fila",
          valor: (d) =>
            botonQuitar(d.requiere, recargar, {
              titulo: `¿Quitar el requisito ${d.requiere}?`,
              mensaje: `${paso.nombre} dejará de esperar a que esté hecho.`,
              accion: () => api.borrar(`/pasos/${paso.id}/dependencias/${d.requiere_paso_id}`),
              hecho: "Requisito quitado",
            }),
        },
      ],
    }),
  ];
}

async function anadirRequisito(paso, candidatos, recargar) {
  const anadido = await formularioEnDialogo({
    titulo: `¿Qué hay que hacer antes de ${paso.nombre}?`,
    campos: [
      {
        nombre: "requiere_paso_id",
        etiqueta: "Paso",
        tipo: "seleccion",
        numerico: true,
        obligatorio: true,
        opciones: candidatos.map((p) => ({ valor: p.id, texto: p.nombre })),
      },
    ],
    enviar: "Añadir",
    alEnviar: (datos) => api.post(`/pasos/${paso.id}/dependencias`, datos),
  });
  if (anadido) {
    avisar("Requisito añadido");
    recargar();
  }
}

// ---------- Documentos que pide ----------

function documentosDelPaso(paso, documentos, tipos, recargar) {
  const yaPedidos = new Set(documentos.map((d) => d.tipo_documento_id));
  const candidatos = tipos.filter((t) => !yaPedidos.has(t.id));

  return [
    cabecera(
      {
        nivel: "h2",
        titulo: "Documentos que pide",
        sub: "Los tipos se crean en Tipos de documento.",
      },
      el(
        "button",
        {
          class: "btn",
          disabled: candidatos.length === 0,
          onclick: () => anadirDocumento(paso, candidatos, recargar),
        },
        "+ Añadir documento",
      ),
    ),
    tabla({
      filas: documentos,
      vacio: "Este paso no pide documentos.",
      columnas: [
        { titulo: "Documento", valor: (d) => d.nombre },
        { titulo: "Obligatorio", valor: (d) => interruptor(paso, d) },
        {
          titulo: "",
          clase: "acciones-fila",
          valor: (d) =>
            botonQuitar(d.nombre, recargar, {
              titulo: `¿Dejar de pedir ${d.nombre}?`,
              mensaje: "Solo se quita de este paso. Los ficheros ya subidos no se borran.",
              accion: () => api.borrar(`/pasos/${paso.id}/documentos/${d.tipo_documento_id}`),
              hecho: "Documento quitado del paso",
            }),
        },
      ],
    }),
  ];
}

// Casilla que guarda al marcarla. Si la API falla, vuelve a como estaba.
function interruptor(paso, documento) {
  return el("input", {
    type: "checkbox",
    checked: documento.obligatorio,
    "aria-label": `${documento.nombre}: obligatorio`,
    onchange: async (evento) => {
      const casilla = evento.target;
      const obligatorio = casilla.checked;
      casilla.disabled = true;
      const ruta = `/pasos/${paso.id}/documentos/${documento.tipo_documento_id}`;
      const bien = await hacer(
        () => api.put(ruta, { obligatorio }),
        `${documento.nombre}: ${obligatorio ? "obligatorio" : "opcional"}`,
      );
      if (!bien) casilla.checked = !obligatorio;
      casilla.disabled = false;
      casilla.focus();
    },
  });
}

async function anadirDocumento(paso, candidatos, recargar) {
  const anadido = await formularioEnDialogo({
    titulo: `Documento para ${paso.nombre}`,
    campos: [
      {
        nombre: "tipo",
        etiqueta: "Tipo de documento",
        tipo: "seleccion",
        numerico: true,
        obligatorio: true,
        opciones: candidatos.map((t) => ({ valor: t.id, texto: t.nombre })),
      },
      { nombre: "obligatorio", etiqueta: "Obligatorio", tipo: "casilla" },
    ],
    valores: { obligatorio: true },
    enviar: "Añadir",
    alEnviar: ({ tipo, obligatorio }) =>
      api.put(`/pasos/${paso.id}/documentos/${tipo}`, { obligatorio }),
  });
  if (anadido) {
    avisar("Documento añadido");
    recargar();
  }
}

function botonQuitar(nombre, recargar, borrado) {
  return el(
    "button",
    {
      class: "btn pequeno",
      "aria-label": `Quitar ${nombre}`,
      onclick: async () => {
        if (await borrarConfirmando({ aceptar: "Quitar", ...borrado })) recargar();
      },
    },
    "Quitar",
  );
}
