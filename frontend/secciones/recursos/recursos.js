// Sección Recursos del aula (Configuración): vídeos, documentos y enlaces. Los de un
// paso los ve cada profe al llegar a él; los generales no van con ningún paso.
// Asignar uno a una profe concreta se hace en la ficha de la profe.
//
// API: GET /recursos?programa_id= · POST /recursos · PATCH, DELETE /recursos/{id}
//      GET /programas (para elegir el paso)

import { api } from "../../js/api.js";
import { avisar } from "../../js/ui/avisos.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import { TIPOS_RECURSO, textoDe } from "../configuracion/datos.js";
import { borrarConfirmando, cabecera, filtro, zona } from "../configuracion/lista.js";

const GENERALES = "generales";

export async function montar(contenedor) {
  const programas = await api.get("/programas");
  const nombrePrograma = Object.fromEntries(
    programas.map((g) => [g.id, `${g.nombre} (${g.pais})`]),
  );
  const campos = camposDe(programas, nombrePrograma);
  let elegido = "";

  const { caja, recargar } = zona(async () => {
    const soloGenerales = elegido === GENERALES;
    const recursos = await api.get("/recursos", { programa_id: soloGenerales ? "" : elegido });
    const filas = soloGenerales ? recursos.filter((r) => r.paso_id === null) : recursos;
    return tablaDeRecursos(filas, nombrePrograma, campos, recargar);
  });

  contenedor.append(
    cabecera(
      {
        titulo: "Recursos del aula",
        sub: "Vídeos, documentos y enlaces. Los de un paso se ven al llegar a él.",
      },
      filtro({
        etiqueta: "Filtrar por programa",
        opciones: [
          { valor: "", texto: "Todos" },
          { valor: GENERALES, texto: "Generales" },
          ...programas.map((g) => ({ valor: g.id, texto: nombrePrograma[g.id] })),
        ],
        alCambiar: (valor) => {
          elegido = valor;
          recargar();
        },
      }),
      el(
        "button",
        { class: "btn primario", onclick: () => crear(campos, recargar) },
        "+ Nuevo recurso",
      ),
    ),
    caja,
  );
  recargar();
}

function camposDe(programas, nombrePrograma) {
  return [
    { nombre: "titulo", etiqueta: "Título", obligatorio: true, maxlength: 200 },
    {
      nombre: "tipo",
      etiqueta: "Tipo",
      tipo: "seleccion",
      obligatorio: true,
      opciones: TIPOS_RECURSO,
    },
    {
      nombre: "url",
      etiqueta: "Dirección (URL)",
      tipo: "url",
      obligatorio: true,
      maxlength: 2000,
      patron: "https?://.+",
      ejemplo: "https://…",
    },
    {
      nombre: "paso_id",
      etiqueta: "Paso",
      tipo: "seleccion",
      numerico: true,
      vacio: "General (sin paso)",
      opciones: programas.flatMap((g) =>
        g.pasos.map((p) => ({ valor: p.id, texto: `${nombrePrograma[g.id]} · ${p.nombre}` })),
      ),
    },
  ];
}

function tablaDeRecursos(recursos, nombrePrograma, campos, recargar) {
  return tabla({
    filas: recursos,
    vacio: "No hay recursos aquí. Añade uno con «Nuevo recurso».",
    columnas: [
      { titulo: "Título", valor: enlace, ordenar: (r) => r.titulo },
      {
        titulo: "Tipo",
        valor: (r) => textoDe(TIPOS_RECURSO, r.tipo),
        ordenar: (r) => textoDe(TIPOS_RECURSO, r.tipo),
      },
      { titulo: "Programa", valor: (r) => nombrePrograma[r.programa_id] },
      { titulo: "Paso", valor: (r) => r.paso ?? "General" },
      {
        titulo: "Asignado a",
        valor: (r) => r.asignaciones,
        clase: "num",
        ordenar: (r) => r.asignaciones,
      },
      { titulo: "", valor: (r) => acciones(r, campos, recargar), clase: "acciones-fila" },
    ],
  });
}

function enlace(recurso) {
  return el("a", { href: recurso.url, target: "_blank", rel: "noopener" }, recurso.titulo);
}

function acciones(recurso, campos, recargar) {
  const boton = (texto, onclick) => el("button", { class: "btn pequeno", onclick }, texto);
  return el(
    "div",
    { class: "acciones-fila" },
    boton("Editar", () => editar(recurso, campos, recargar)),
    boton("Borrar", () => borrarRecurso(recurso, recargar)),
  );
}

async function crear(campos, recargar) {
  const creado = await formularioEnDialogo({
    titulo: "Nuevo recurso",
    campos,
    enviar: "Crear recurso",
    alEnviar: (datos) => api.post("/recursos", datos),
  });
  if (creado) {
    avisar(`${creado.titulo} creado`);
    recargar();
  }
}

async function editar(recurso, campos, recargar) {
  const guardado = await formularioEnDialogo({
    titulo: `Editar ${recurso.titulo}`,
    campos,
    valores: recurso,
    alEnviar: (_, cambios) =>
      Object.keys(cambios).length ? api.patch(`/recursos/${recurso.id}`, cambios) : recurso,
  });
  if (guardado) {
    avisar("Cambios guardados");
    recargar();
  }
}

async function borrarRecurso(recurso, recargar) {
  const n = recurso.asignaciones;
  const asignado =
    n === 1
      ? "1 profe lo tiene asignado y dejará de verlo. "
      : `${n} profes lo tienen asignado y dejarán de verlo. `;
  const borrado = await borrarConfirmando({
    titulo: `¿Borrar ${recurso.titulo}?`,
    mensaje: `${n > 0 ? asignado : ""}No se puede deshacer.`,
    accion: () => api.borrar(`/recursos/${recurso.id}`),
    hecho: `${recurso.titulo} borrado`,
  });
  if (borrado) recargar();
}
