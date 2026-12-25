// Sección Programas (Configuración): los de cada país (crèche, primaria…).
// Al pulsar uno se abre su recorrido (secciones/programa/programa.js).
//
// La URL admite ?pais=IE para llegar ya filtrada desde Países.
//
// API: GET /programas?pais= · POST /programas · PATCH /programas/{id} · DELETE /programas/{id}

import { api } from "../../js/api.js";
import { ir } from "../../js/router.js";
import { avisar } from "../../js/ui/avisos.js";
import { chip } from "../../js/ui/chips.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import { conCodigo } from "../configuracion/datos.js";
import { borrarConfirmando, cabecera, filtro, hacer, zona } from "../configuracion/lista.js";

const NOMBRE = {
  nombre: "nombre",
  etiqueta: "Nombre",
  obligatorio: true,
  maxlength: 100,
  ejemplo: "Primaria",
};
const CODIGO = {
  nombre: "codigo",
  etiqueta: "Código",
  maxlength: 50,
  patron: "[a-z0-9_]+",
  ayuda: "Minúsculas, números y _. Si lo dejas vacío, sale del nombre.",
};

export async function montar(contenedor, params) {
  const paises = await api.get("/paises");
  const nombrePais = Object.fromEntries(paises.map((p) => [p.codigo, p.nombre]));
  let pais = params.pais ?? "";

  const { caja, recargar } = zona(async () =>
    tablaDeProgramas(await api.get("/programas", { pais }), nombrePais, recargar),
  );

  contenedor.append(
    cabecera(
      { titulo: "Programas", sub: "Pulsa uno para ver y editar su recorrido." },
      filtro({
        etiqueta: "Filtrar por país",
        valor: pais,
        opciones: [
          { valor: "", texto: "Todos los países" },
          ...paises.map((p) => ({ valor: p.codigo, texto: p.nombre })),
        ],
        alCambiar: (elegido) => {
          pais = elegido;
          recargar();
        },
      }),
      el(
        "button",
        { class: "btn primario", onclick: () => crear(paises, pais) },
        "+ Nuevo programa",
      ),
    ),
    caja,
  );
  recargar();
}

function tablaDeProgramas(programas, nombrePais, recargar) {
  return tabla({
    filas: programas,
    vacio: "No hay programas todavía. Crea el primero con «Nuevo programa».",
    alPulsar: (g) => ir(`#/programas/${g.id}`),
    columnas: [
      {
        titulo: "País",
        valor: (g) => nombrePais[g.pais] ?? g.pais,
        ordenar: (g) => nombrePais[g.pais] ?? g.pais,
      },
      { titulo: "Nombre", valor: (g) => g.nombre, ordenar: (g) => g.nombre },
      { titulo: "Código", valor: (g) => g.codigo, ordenar: (g) => g.codigo },
      {
        titulo: "Pasos",
        valor: (g) => g.pasos.length,
        clase: "num",
        ordenar: (g) => g.pasos.length,
      },
      { titulo: "Profes", valor: (g) => g.profes, clase: "num", ordenar: (g) => g.profes },
      { titulo: "Estado", valor: (g) => chip(g.activo, g.activo ? "Activo" : "Desactivado") },
      { titulo: "", valor: (g) => acciones(g, recargar), clase: "acciones-fila" },
    ],
  });
}

function acciones(programa, recargar) {
  const enUso = programa.pasos.length > 0 || programa.profes > 0;
  return el(
    "div",
    { class: "acciones-fila" },
    el("button", { class: "btn pequeno", onclick: () => editar(programa, recargar) }, "Editar"),
    el(
      "button",
      { class: "btn pequeno", onclick: () => cambiarActivo(programa, recargar) },
      programa.activo ? "Desactivar" : "Activar",
    ),
    el(
      "button",
      {
        class: "btn pequeno",
        disabled: enUso,
        title: enUso ? "Tiene pasos o profes: desactívalo en lugar de borrarlo" : null,
        onclick: () => borrarPrograma(programa, recargar),
      },
      "Borrar",
    ),
  );
}

async function crear(paises, pais) {
  const activos = paises.filter((p) => p.activo);
  if (activos.length === 0) {
    avisar("Primero crea o activa un país en la sección Países", "info");
    return;
  }
  const creado = await formularioEnDialogo({
    titulo: "Nuevo programa",
    campos: [
      {
        nombre: "pais",
        etiqueta: "País",
        tipo: "seleccion",
        obligatorio: true,
        opciones: activos.map((p) => ({ valor: p.codigo, texto: p.nombre })),
        ayuda: "No se puede cambiar después.",
      },
      NOMBRE,
      CODIGO,
    ],
    valores: { pais },
    enviar: "Crear programa",
    alEnviar: (datos) => api.post("/programas", conCodigo(datos)),
  });
  if (creado) {
    avisar(`${creado.nombre} creado. Añade ahora sus pasos`);
    ir(`#/programas/${creado.id}`);
  }
}

async function editar(programa, recargar) {
  const guardado = await formularioEnDialogo({
    titulo: `Editar ${programa.nombre}`,
    campos: [
      NOMBRE,
      { ...CODIGO, obligatorio: true, ayuda: "Minúsculas, números y _." },
      { nombre: "activo", etiqueta: "Activo", tipo: "casilla" },
    ],
    valores: programa,
    alEnviar: (_, cambios) =>
      Object.keys(cambios).length ? api.patch(`/programas/${programa.id}`, cambios) : programa,
  });
  if (guardado) {
    avisar("Cambios guardados");
    recargar();
  }
}

async function cambiarActivo(programa, recargar) {
  const bien = await hacer(
    () => api.patch(`/programas/${programa.id}`, { activo: !programa.activo }),
    `${programa.nombre} ${programa.activo ? "desactivado" : "activado"}`,
  );
  if (bien) recargar();
}

async function borrarPrograma(programa, recargar) {
  const borrado = await borrarConfirmando({
    titulo: `¿Borrar ${programa.nombre}?`,
    mensaje: "No se puede deshacer.",
    accion: () => api.borrar(`/programas/${programa.id}`),
    hecho: `${programa.nombre} borrado`,
  });
  if (borrado) recargar();
}
