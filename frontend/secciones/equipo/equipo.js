// Sección Equipo: alta, edición, desactivación e invitación de miembros del equipo.
//
// API:
//   GET   /equipo
//   POST  /equipo
//   PATCH /equipo/{id}
//   POST  /equipo/{id}/invitacion

import { api } from "../../js/api.js";
import { avisar, avisarError } from "../../js/ui/avisos.js";
import { chip } from "../../js/ui/chips.js";
import { confirmar } from "../../js/ui/confirmar.js";
import { el } from "../../js/ui/dom.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { tabla } from "../../js/ui/tabla.js";

const ROLES = [
  { valor: "admin", etiqueta: "Administradora" },
  { valor: "orientadora", etiqueta: "Orientadora" },
];

const CAMPOS_ALTA = [
  { nombre: "nombre", etiqueta: "Nombre", obligatorio: true, maxlength: 120, ejemplo: "Ana Pérez" },
  { nombre: "email", etiqueta: "Email", tipo: "email", obligatorio: true, maxlength: 180, ejemplo: "ana@profesnomadas.com" },
  { nombre: "rol", etiqueta: "Rol", tipo: "select", obligatorio: true, opciones: ROLES },
];

export function montar(contenedor) {
  const lista = el("div", {}, el("p", { class: "sub" }, "Cargando…"));
  const avisoInvitacion = el("div");

  contenedor.append(
    el(
      "div",
      { class: "cabecera" },
      el(
        "div",
        {},
        el("h1", {}, "Equipo"),
        el("p", { class: "sub" }, "Personas del equipo con acceso a la pantalla de gestión."),
      ),
      el("button", { class: "btn primario", onclick: () => crear(recargar) }, "+ Nuevo miembro"),
    ),
    avisoInvitacion,
    lista,
  );

  async function recargar() {
    try {
      const miembros = await api.get("/equipo");
      lista.replaceChildren(tablaDeEquipo(miembros, recargar, avisoInvitacion));
    } catch (error) {
      lista.replaceChildren(
        el("p", { class: "error-form" }, error.message),
        el("button", { class: "btn", onclick: recargar }, "Reintentar"),
      );
    }
  }

  recargar();
}

function tablaDeEquipo(miembros, recargar, avisoInvitacion) {
  return tabla({
    filas: miembros,
    vacio: "Todavía no hay miembros en el equipo.",
    columnas: [
      { titulo: "Nombre", valor: (m) => m.nombre, ordenar: (m) => m.nombre },
      { titulo: "Email", valor: (m) => m.email, ordenar: (m) => m.email },
      { titulo: "Rol", valor: (m) => (m.rol === "admin" ? "Administradora" : "Orientadora"), ordenar: (m) => m.rol },
      { titulo: "Estado", valor: (m) => chip(m.activo, m.activo ? "Activo" : "Desactivado") },
      { titulo: "", valor: (m) => acciones(m, recargar, avisoInvitacion), clase: "acciones-fila" },
    ],
  });
}

function acciones(miembro, recargar, avisoInvitacion) {
  return el(
    "div",
    { class: "acciones-fila" },
    el("button", { class: "btn pequeno", onclick: () => editar(miembro, recargar) }, "Editar"),
    el(
      "button",
      { class: "btn pequeno", onclick: () => invitar(miembro, avisoInvitacion) },
      "Invitar",
    ),
    el(
      "button",
      { class: "btn pequeno", onclick: () => cambiarActivo(miembro, recargar) },
      miembro.activo ? "Desactivar" : "Activar",
    ),
  );
}

async function crear(recargar) {
  const creado = await formularioEnDialogo({
    titulo: "Nuevo miembro del equipo",
    campos: CAMPOS_ALTA,
    enviar: "Crear miembro",
    alEnviar: (datos) => api.post("/equipo", datos),
  });
  if (creado) {
    avisar(`${creado.nombre} añadido al equipo`);
    recargar();
  }
}

async function editar(miembro, recargar) {
  const campos = [
    ...CAMPOS_ALTA,
    { nombre: "activo", etiqueta: "Activo (puede entrar a la gestión)", tipo: "casilla" },
  ];
  const guardado = await formularioEnDialogo({
    titulo: `Editar ${miembro.nombre}`,
    campos,
    valores: miembro,
    alEnviar: (_, cambios) =>
      Object.keys(cambios).length ? api.patch(`/equipo/${miembro.id}`, cambios) : miembro,
  });
  if (guardado) {
    avisar("Cambios guardados");
    recargar();
  }
}

async function cambiarActivo(miembro, recargar) {
  if (miembro.activo) {
    const seguro = await confirmar({
      titulo: `¿Desactivar a ${miembro.nombre}?`,
      mensaje: "Perderá el acceso a la pantalla de gestión. Si es la última administradora, la API no lo permitirá.",
      aceptar: "Desactivar",
      peligro: true,
    });
    if (!seguro) return;
  }
  try {
    await api.patch(`/equipo/${miembro.id}`, { activo: !miembro.activo });
    avisar(miembro.activo ? `${miembro.nombre} desactivado` : `${miembro.nombre} activado`);
    recargar();
  } catch (error) {
    // Aquí sale el aviso 422 si es la última administradora
    avisarError(error);
  }
}

async function invitar(miembro, avisoInvitacion) {
  try {
    const res = await api.post(`/equipo/${miembro.id}/invitacion`);
    const enlace = res.enlace || res.url || res.invitacion || JSON.stringify(res);
    avisoInvitacion.replaceChildren(
      el(
        "div",
        { class: "aviso ok", style: "margin-bottom: 1rem; display: flex; gap: 0.75rem; align-items: center; flex-wrap: wrap;" },
        el("span", {}, `Enlace de activación para ${miembro.nombre}:`),
        el("code", {}, enlace),
        el(
          "button",
          {
            class: "btn pequeno",
            onclick: () => {
              navigator.clipboard?.writeText(enlace);
              avisar("Enlace copiado al portapapeles");
            },
          },
          "Copiar enlace",
        ),
      ),
    );
  } catch (error) {
    avisarError(error);
  }
}