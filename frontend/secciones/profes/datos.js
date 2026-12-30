// Ficha de la profe · Datos: los de su seguimiento, los personales y sus asignaturas.
//
// Los personales (nombre, email, teléfono) viven aparte y solo se piden aquí: ni el
// listado ni el seguimiento los usan. Se pueden borrar (derecho al olvido) y la profe
// sigue existiendo con su código.
//
// API: PATCH /profes/{id} · GET, PUT, PATCH y DELETE /profes/{id}/datos-personales ·
//      GET y POST /profes/{id}/asignaturas · DELETE /profes/{id}/asignaturas/{asignatura}
//      GET /programas · GET /paises · GET /equipo (para los desplegables)

import { api } from "../../js/api.js";
import { avisar, avisarError } from "../../js/ui/avisos.js";
import { chip } from "../../js/ui/chips.js";
import { confirmar } from "../../js/ui/confirmar.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";
import { fecha } from "./fechas.js";
import { elegibles, ESTADOS_PROFE, nombresDePais, opcionesDePrograma } from "./opciones.js";

export async function datos(profe, recargar) {
  const [personales, asignaturas] = await Promise.all([
    api.get(`/profes/${profe.id}/datos-personales`),
    api.get(`/profes/${profe.id}/asignaturas`),
  ]);
  return el(
    "div",
    {},
    bloqueDeSeguimiento(profe, recargar),
    bloquePersonal(profe, personales, recargar),
    bloqueDeAsignaturas(profe, asignaturas, recargar),
  );
}

// Un bloque con su título, sus botones a la derecha y su contenido.
function bloque(titulo, botones, ...contenido) {
  return el(
    "section",
    { style: "margin-bottom: 1.8rem;" },
    el(
      "div",
      { class: "cabecera", style: "align-items: center; margin-bottom: .7rem;" },
      el("h2", {}, titulo),
      el("div", { class: "acciones-fila" }, botones),
    ),
    contenido,
  );
}

function boton(texto, onclick) {
  return el("button", { class: "btn pequeno", onclick }, texto);
}

// Pares "etiqueta: valor" en un recuadro como el de las tablas.
function listaDeDatos(pares) {
  return el(
    "dl",
    {
      class: "tabla-wrap",
      style:
        "margin: 0; padding: 1rem; display: grid; gap: .9rem; " +
        "grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));",
    },
    pares.map(([etiqueta, valor]) =>
      el(
        "div",
        {},
        el("dt", { class: "sub", style: "margin: 0;" }, etiqueta),
        el("dd", { style: "margin: .15rem 0 0; overflow-wrap: anywhere;" }, valor ?? "—"),
      ),
    ),
  );
}

// ---------- Datos de su seguimiento ----------

function bloqueDeSeguimiento(profe, recargar) {
  return bloque(
    "Datos de la profe",
    [boton("Editar datos", () => editarProfe(profe, recargar))],
    listaDeDatos([
      ["Código", profe.codigo],
      ["Programa", profe.programa_nombre],
      ["Estado", chip(profe.estado)],
      ["Fecha de alta", fecha(profe.fecha_alta)],
      ["Orientadora", profe.orientadora],
      ["Vive en destino", profe.vive_en_destino ? "Sí" : "No"],
    ]),
  );
}

async function editarProfe(profe, recargar) {
  let programas, paises, equipo;
  try {
    [programas, paises, equipo] = await Promise.all([
      api.get("/programas"),
      api.get("/paises"),
      api.get("/equipo"),
    ]);
  } catch (error) {
    avisarError(error);
    return;
  }
  const tieneEventos = profe.eventos.length > 0;
  const guardado = await formularioEnDialogo({
    titulo: `Editar ${profe.codigo}`,
    campos: [
      {
        nombre: "estado",
        etiqueta: "Estado",
        tipo: "seleccion",
        obligatorio: true,
        opciones: ESTADOS_PROFE,
      },
      {
        nombre: "orientadora_id",
        etiqueta: "Orientadora",
        tipo: "seleccion",
        vacio: "Sin orientadora",
        opciones: elegibles(equipo, profe.orientadora_id).map((m) => ({
          valor: m.id,
          texto: m.activo ? m.nombre : `${m.nombre} (desactivada)`,
        })),
      },
      { nombre: "fecha_alta", etiqueta: "Fecha de alta", tipo: "fecha", obligatorio: true },
      {
        nombre: "programa_id",
        etiqueta: "Programa",
        tipo: "seleccion",
        numerico: true,
        obligatorio: true,
        soloLectura: tieneEventos,
        opciones: opcionesDePrograma(
          elegibles(programas, profe.programa_id),
          nombresDePais(paises),
        ),
        ayuda: tieneEventos
          ? "No se puede cambiar: ya tiene pasos registrados en este programa."
          : "Se puede cambiar mientras no tenga pasos registrados.",
      },
      {
        // Sin `patron`: los códigos del histórico ("Profe 1316") no lo cumplen y no
        // dejarían guardar los demás campos. Si el código cambia, lo comprueba la API.
        nombre: "codigo",
        etiqueta: "Código",
        obligatorio: true,
        maxlength: 20,
        ayuda: "Letras sin tildes, números, guiones y _, sin espacios.",
      },
      { nombre: "vive_en_destino", etiqueta: "Ya vive en el país de destino", tipo: "casilla" },
    ],
    valores: profe,
    alEnviar: (_, cambios) =>
      Object.keys(cambios).length ? api.patch(`/profes/${profe.id}`, cambios) : profe,
  });
  if (guardado) {
    avisar("Cambios guardados");
    recargar();
  }
}

// ---------- Datos personales ----------

function bloquePersonal(profe, personales, recargar) {
  if (!personales) {
    return bloque(
      "Datos personales",
      [boton("Añadir datos", () => editarPersonales(profe, null, recargar))],
      el("p", { class: "sub" }, "No tiene datos personales: nunca se guardaron o se borraron."),
    );
  }
  return bloque(
    "Datos personales",
    [
      boton("Editar datos personales", () => editarPersonales(profe, personales, recargar)),
      boton("Borrar datos personales", () => olvidar(profe, recargar)),
    ],
    listaDeDatos([
      ["Nombre", personales.nombre],
      ["Email", personales.email],
      ["Teléfono", personales.telefono],
    ]),
  );
}

async function editarPersonales(profe, personales, recargar) {
  const ruta = `/profes/${profe.id}/datos-personales`;
  const guardado = await formularioEnDialogo({
    titulo: `${personales ? "Editar" : "Añadir"} datos personales de ${profe.codigo}`,
    campos: [
      {
        nombre: "nombre",
        etiqueta: "Nombre",
        obligatorio: true,
        maxlength: 200,
        patron: ".*\\S.*", // no solo espacios
      },
      { nombre: "email", etiqueta: "Email", tipo: "email", maxlength: 320 },
      {
        nombre: "telefono",
        etiqueta: "Teléfono",
        maxlength: 20,
        ejemplo: "+353 87 123 4567",
      },
    ],
    valores: personales ?? {},
    alEnviar: (todos, cambios) => {
      if (!personales) return api.put(ruta, todos);
      return Object.keys(cambios).length ? api.patch(ruta, cambios) : personales;
    },
  });
  if (guardado) {
    avisar("Datos personales guardados");
    recargar();
  }
}

async function olvidar(profe, recargar) {
  const seguro = await confirmar({
    titulo: `¿Borrar los datos personales de ${profe.codigo}?`,
    mensaje:
      "Derecho al olvido: se borran su nombre, email y teléfono, y no se puede deshacer. " +
      "Su seguimiento se queda, solo con el código. Los documentos que haya subido no se " +
      "borran aquí.",
    aceptar: "Borrar datos personales",
    peligro: true,
  });
  if (!seguro) return;
  try {
    await api.borrar(`/profes/${profe.id}/datos-personales`);
    avisar(`Datos personales de ${profe.codigo} borrados`);
    recargar();
  } catch (error) {
    avisarError(error);
  }
}

// ---------- Asignaturas ----------

function bloqueDeAsignaturas(profe, asignaturas, recargar) {
  return bloque(
    "Asignaturas",
    [boton("Añadir asignatura", () => anadirAsignatura(profe, recargar))],
    tabla({
      filas: asignaturas,
      vacio: "No tiene asignaturas. En secundaria, el registro va por materias.",
      columnas: [
        { titulo: "Asignatura", valor: (a) => a },
        {
          titulo: "",
          clase: "acciones-fila",
          valor: (a) =>
            el(
              "button",
              {
                class: "btn pequeno",
                "aria-label": `Quitar ${a}`,
                onclick: () => quitarAsignatura(profe, a, recargar),
              },
              "Quitar",
            ),
        },
      ],
    }),
  );
}

async function anadirAsignatura(profe, recargar) {
  const creada = await formularioEnDialogo({
    titulo: "Añadir asignatura",
    campos: [
      {
        nombre: "asignatura",
        etiqueta: "Asignatura",
        obligatorio: true,
        maxlength: 100,
        ejemplo: "Matemáticas",
        // Para quitarla va en la URL, y con una barra la API no la encontraría.
        patron: "[^\\/]*[^\\/\\s][^\\/]*",
        ayuda: "Para la que se registra en el Teaching Council. Sin barras (/).",
      },
    ],
    enviar: "Añadir",
    alEnviar: async (nueva) => {
      try {
        return await api.post(`/profes/${profe.id}/asignaturas`, nueva);
      } catch (error) {
        // El mensaje general de la API enseñaría el identificador interno de la profe.
        if (error.estado === 409) error.message = "La profe ya tiene esa asignatura";
        throw error;
      }
    },
  });
  if (creada) {
    avisar(`${creada.asignatura} añadida`);
    recargar();
  }
}

async function quitarAsignatura(profe, asignatura, recargar) {
  const seguro = await confirmar({
    titulo: `¿Quitar ${asignatura}?`,
    mensaje: "La profe dejará de tener esta asignatura. Se puede volver a añadir.",
    aceptar: "Quitar",
    peligro: true,
  });
  if (!seguro) return;
  try {
    await api.borrar(`/profes/${profe.id}/asignaturas/${encodeURIComponent(asignatura)}`);
    avisar(`${asignatura} quitada`);
    recargar();
  } catch (error) {
    avisarError(error);
  }
}
