// Recorrido de un programa (#/programas/:id): sus pasos en orden. Aquí se crean,
// editan, suben, bajan y borran. Al pulsar un paso se abre su ficha
// (secciones/paso/paso.js), con sus dependencias y los documentos que pide.
//
// API: GET /programas/{id} · GET, POST /programas/{id}/pasos · PUT /programas/{id}/pasos/orden
//      GET /programas/{id}/dependencias · GET /pasos/{id}/documentos · PATCH, DELETE /pasos/{id}

import { api } from "../../js/api.js";
import { ir } from "../../js/router.js";
import { avisar } from "../../js/ui/avisos.js";
import { chip } from "../../js/ui/chips.js";
import { el } from "../../js/ui/dom.js";
import { tabla } from "../../js/ui/tabla.js";
import { avisoAlBorrarPaso, mover, RESPONSABLES, textoDe } from "../configuracion/datos.js";
import { crearPaso, editarPaso } from "../configuracion/formulario-paso.js";
import { borrarConfirmando, cabecera, hacer, zona } from "../configuracion/lista.js";

export async function montar(contenedor, { id }) {
  const programa = await api.get(`/programas/${id}`);

  const { caja, recargar } = zona(async () => {
    const [pasos, dependencias] = await Promise.all([
      api.get(`/programas/${id}/pasos`),
      api.get(`/programas/${id}/dependencias`),
    ]);
    const documentos = await Promise.all(pasos.map((p) => api.get(`/pasos/${p.id}/documentos`)));
    const filas = pasos.map((paso, i) => ({
      ...paso,
      requiere: dependencias.filter((d) => d.paso_id === paso.id).map((d) => d.requiere),
      documentos: documentos[i].length,
    }));
    return tablaDePasos(programa, filas, dependencias, recargar);
  });

  contenedor.append(
    el("p", {}, el("a", { href: `#/programas?pais=${programa.pais}` }, "← Programas")),
    cabecera(
      {
        titulo: `${programa.nombre} (${programa.pais})`,
        sub: "El recorrido, en orden. Pulsa un paso para ver qué requiere y qué documentos pide.",
      },
      !programa.activo && chip(false, "Desactivado"),
      el(
        "button",
        {
          class: "btn primario",
          onclick: async () => {
            const creado = await crearPaso(id);
            if (!creado) return;
            avisar(`${creado.nombre} añadido al final`);
            recargar();
          },
        },
        "+ Nuevo paso",
      ),
    ),
    caja,
  );
  recargar();
}

function tablaDePasos(programa, pasos, dependencias, recargar) {
  const ids = pasos.map((p) => p.id);
  const contexto = { programa, ids, dependencias, recargar };
  return tabla({
    filas: pasos,
    vacio: "Este programa no tiene pasos. Añade el primero con «Nuevo paso».",
    alPulsar: (p) => ir(`#/programas/${programa.id}/pasos/${p.id}`),
    // Sin columnas ordenables: aquí el orden es el del recorrido.
    columnas: [
      { titulo: "Nº", valor: (p) => ids.indexOf(p.id) + 1, clase: "num" },
      { titulo: "Paso", valor: (p) => p.nombre },
      { titulo: "Quién lo hace", valor: quien },
      { titulo: "Requiere", valor: (p) => p.requiere.join(", ") },
      { titulo: "Documentos", valor: (p) => p.documentos || null, clase: "num" },
      { titulo: "", valor: (p) => acciones(p, contexto), clase: "acciones-fila" },
    ],
  });
}

function quien(paso) {
  const responsable = textoDe(RESPONSABLES, paso.responsable);
  return paso.depende_de_externo ? `${responsable} (${paso.depende_de_externo})` : responsable;
}

function acciones(paso, { programa, ids, dependencias, recargar }) {
  const posicion = ids.indexOf(paso.id);
  const botonMover = (salto, flecha, verbo, enExtremo) =>
    el(
      "button",
      {
        class: "btn pequeno",
        id: `mover-${paso.id}-${salto}`,
        disabled: enExtremo,
        "aria-label": `${verbo} ${paso.nombre}`,
        title: verbo,
        onclick: (evento) => cambiarOrden(evento.currentTarget, salto),
      },
      flecha,
    );

  async function cambiarOrden(boton, salto) {
    // Hasta que se repinte la tabla, ningún otro cambio de orden: partiría del antiguo.
    const botones = boton.closest("table").querySelectorAll("button[id^=mover-]");
    const apagados = [...botones].filter((b) => !b.disabled);
    for (const b of apagados) b.disabled = true;
    const bien = await hacer(
      () => api.put(`/programas/${programa.id}/pasos/orden`, { pasos: mover(ids, paso.id, salto) }),
      `${paso.nombre} ${salto < 0 ? "subido" : "bajado"}`,
    );
    if (!bien) {
      for (const b of apagados) b.disabled = false;
      return;
    }
    await recargar();
    // La tabla es nueva: se devuelve el foco para poder seguir moviendo con el teclado.
    const mismo = document.getElementById(`mover-${paso.id}-${salto}`);
    const destino = mismo?.disabled ? document.getElementById(`mover-${paso.id}-${-salto}`) : mismo;
    destino?.focus();
  }

  return el(
    "div",
    { class: "acciones-fila" },
    botonMover(-1, "↑", "Subir", posicion === 0),
    botonMover(1, "↓", "Bajar", posicion === ids.length - 1),
    el(
      "button",
      {
        class: "btn pequeno",
        onclick: async () => {
          if (!(await editarPaso(paso))) return;
          avisar("Cambios guardados");
          recargar();
        },
      },
      "Editar",
    ),
    el(
      "button",
      {
        class: "btn pequeno",
        onclick: async () => {
          const borrado = await borrarConfirmando({
            titulo: `¿Borrar el paso ${paso.nombre}?`,
            mensaje: avisoAlBorrarPaso(paso, dependencias),
            accion: () => api.borrar(`/pasos/${paso.id}`),
            hecho: `${paso.nombre} borrado`,
          });
          if (borrado) recargar();
        },
      },
      "Borrar",
    ),
  );
}
