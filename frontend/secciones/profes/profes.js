// Sección Profes: el listado. Al pulsar una fila se abre su ficha (ficha.js).
//
// Solo sale el código de cada profe (P0005): los datos personales van en su ficha.
//
// API: GET /profes?pais=&programa_id=&estado= · POST /profes · GET /paises · GET /programas

import { api } from "../../js/api.js";
import { ir } from "../../js/router.js";
import { avisar } from "../../js/ui/avisos.js";
import { chip } from "../../js/ui/chips.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import { FILTROS, filtrar, urgencia, urlListado } from "./filtros.js";

const ESTADOS = [
  { valor: "activa", texto: "Activa" },
  { valor: "pausada", texto: "Pausada" },
  { valor: "finalizada", texto: "Finalizada" },
  { valor: "abandono", texto: "Abandono" },
];
const RITMOS = [
  { valor: "parado", texto: "Parado" },
  { valor: "mas_lento", texto: "Más lento" },
  { valor: "normal", texto: "Normal" },
  { valor: "sin_referencia", texto: "Sin referencia" },
];

export async function montar(contenedor, params) {
  // Los países y programas hacen falta para los filtros y para el alta. Si fallan, el
  // router enseña el error.
  const [paises, programas] = await Promise.all([api.get("/paises"), api.get("/programas")]);
  const nombrePais = Object.fromEntries(paises.map((p) => [p.codigo, p.nombre]));
  const filtros = Object.fromEntries(FILTROS.map((f) => [f, params[f] ?? ""]));

  const total = el("p", { class: "sub", role: "status" });
  const lista = el("div", {}, el("p", { class: "sub" }, "Cargando…"));
  const barra = el("div", {
    style: "display: flex; flex-wrap: wrap; gap: .8rem; margin-bottom: 1rem;",
  });

  contenedor.append(
    el(
      "div",
      { class: "cabecera" },
      el("div", {}, el("h1", {}, "Profes"), total),
      el(
        "button",
        { class: "btn primario", onclick: () => crear(programas, nombrePais, filtros) },
        "+ Nueva profe",
      ),
    ),
    barra,
    lista,
  );

  let profes = null; // null = todavía no se han podido cargar
  let ultima = 0;

  async function recargar() {
    const esta = ++ultima;
    let nuevas;
    try {
      const { pais, programa_id, estado } = filtros;
      nuevas = await api.get("/profes", { pais, programa_id, estado });
    } catch (error) {
      if (esta !== ultima) return;
      profes = null;
      total.textContent = "";
      lista.replaceChildren(
        el("p", { class: "error-form" }, error.message),
        el("button", { class: "btn", onclick: recargar }, "Reintentar"),
      );
      return;
    }
    // Si mientras tanto se ha cambiado otro filtro, esta respuesta ya no vale.
    if (esta !== ultima) return;
    profes = nuevas;
    pintarLista();
  }

  function pintarLista() {
    if (!profes) return;
    const filas = filtrar(profes, filtros);
    total.textContent = filas.length === 1 ? "1 profe" : `${filas.length} profes`;
    lista.replaceChildren(tablaDeProfes(filas, nombrePais, filtros));
  }

  // Guarda el filtro en la URL sin volver a montar la sección, y actualiza la tabla.
  function cambiar(nombre, valor) {
    filtros[nombre] = valor;
    if (nombre === "pais") {
      // Un programa de otro país dejaría la lista vacía sin que se vea por qué.
      const elegido = programas.find((g) => String(g.id) === filtros.programa_id);
      if (valor && elegido?.pais !== valor) filtros.programa_id = "";
      pintarBarra();
      barra.querySelector("select")?.focus();
    }
    history.replaceState(null, "", urlListado(filtros));
    if (nombre === "ritmo" || nombre === "buscar") pintarLista();
    else recargar();
  }

  function pintarBarra() {
    const delPais = programas.filter((g) => !filtros.pais || g.pais === filtros.pais);
    const desplegable = (nombre, etiqueta, todos, opciones) =>
      campo(
        etiqueta,
        el(
          "select",
          { id: `filtro-${nombre}`, onchange: (evento) => cambiar(nombre, evento.target.value) },
          [{ valor: "", texto: todos }, ...opciones].map((o) =>
            el(
              "option",
              { value: String(o.valor), selected: String(o.valor) === filtros[nombre] },
              o.texto,
            ),
          ),
        ),
      );
    barra.replaceChildren(
      desplegable(
        "pais",
        "País",
        "Todos",
        paises.map((p) => ({ valor: p.codigo, texto: p.nombre })),
      ),
      desplegable("programa_id", "Programa", "Todos", opcionesDePrograma(delPais, nombrePais)),
      desplegable("estado", "Estado", "Todos", ESTADOS),
      desplegable("ritmo", "Ritmo", "Todos", RITMOS),
      campo(
        "Buscar",
        el("input", {
          id: "filtro-buscar",
          type: "search",
          value: filtros.buscar,
          placeholder: "Código o paso",
          oninput: (evento) => cambiar("buscar", evento.target.value),
        }),
      ),
    );
  }

  pintarBarra();
  recargar();
}

function campo(etiqueta, control) {
  return el(
    "div",
    { class: "campo", style: "flex: 1 1 150px;" },
    el("label", { for: control.id }, etiqueta),
    control,
  );
}

// Con programas de varios países, "Primaria" a secas no diría de cuál es.
function opcionesDePrograma(programas, nombrePais) {
  const variosPaises = new Set(programas.map((g) => g.pais)).size > 1;
  return programas.map((g) => ({
    valor: g.id,
    texto: variosPaises ? `${g.nombre} (${nombrePais[g.pais] ?? g.pais})` : g.nombre,
  }));
}

function tablaDeProfes(profes, nombrePais, filtros) {
  const hayFiltros = FILTROS.some((f) => filtros[f]);
  return tabla({
    filas: profes,
    vacio: hayFiltros
      ? "No hay profes con estos filtros."
      : "Todavía no hay profes. Da de alta la primera con «Nueva profe».",
    alPulsar: (p) => ir(`#/profes/${p.id}`),
    columnas: [
      { titulo: "Código", valor: (p) => p.codigo, ordenar: (p) => p.codigo },
      { titulo: "Programa", valor: (p) => p.programa_nombre, ordenar: (p) => p.programa_nombre },
      {
        titulo: "País",
        valor: (p) => nombrePais[p.pais] ?? p.pais,
        ordenar: (p) => nombrePais[p.pais] ?? p.pais,
      },
      { titulo: "Paso actual", valor: (p) => p.paso, ordenar: (p) => p.paso },
      {
        titulo: "Días en él",
        valor: (p) => p.dias_en_paso,
        clase: "num",
        ordenar: (p) => p.dias_en_paso,
      },
      // Solo las activas tienen ritmo: en el resto sale "—".
      { titulo: "Ritmo", valor: (p) => p.ritmo && chip(p.ritmo), ordenar: urgencia },
      { titulo: "Estado", valor: (p) => chip(p.estado), ordenar: (p) => p.estado },
    ],
  });
}

async function crear(programas, nombrePais, filtros) {
  const activos = programas.filter((g) => g.activo);
  if (activos.length === 0) {
    avisar("Primero hay que crear o activar un programa", "info");
    return;
  }
  const creada = await formularioEnDialogo({
    titulo: "Nueva profe",
    campos: [
      {
        nombre: "programa_id",
        etiqueta: "Programa",
        tipo: "seleccion",
        numerico: true,
        obligatorio: true,
        // Primera opción sin valor: obliga a elegir en vez de colar el primero.
        opciones: [
          { valor: "", texto: "Elige un programa" },
          ...opcionesDePrograma(activos, nombrePais),
        ],
      },
      {
        nombre: "fecha_alta",
        etiqueta: "Fecha de alta",
        tipo: "fecha",
        obligatorio: true,
        ayuda: "El código (P0001, P0002…) se asigna solo.",
      },
    ],
    valores: { programa_id: filtros.programa_id, fecha_alta: hoy() },
    enviar: "Dar de alta",
    alEnviar: (datos) => api.post("/profes", datos),
  });
  if (creada) {
    avisar(`${creada.codigo} dada de alta`);
    ir(`#/profes/${creada.id}`);
  }
}

// La fecha de aquí en AAAA-MM-DD (toISOString daría la de Londres: de noche, ayer).
function hoy() {
  return new Date().toLocaleDateString("sv-SE");
}
