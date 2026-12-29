// Formularios a partir de una lista de campos, para crear y editar.
//
//   const guardado = await formularioEnDialogo({
//     titulo: "Nuevo país",
//     campos: [
//       { nombre: "codigo", etiqueta: "Código", obligatorio: true, maxlength: 2,
//         patron: "[A-Za-z]{2}", ayuda: "Código ISO de 2 letras, p. ej. FI" },
//       { nombre: "nombre", etiqueta: "Nombre", obligatorio: true },
//       { nombre: "activo", etiqueta: "Activo", tipo: "casilla" },
//     ],
//     valores: { activo: true },               // al editar: los datos actuales
//     enviar: "Crear país",
//     alEnviar: (datos, cambios) => api.post("/paises", datos),
//   });
//   if (guardado) avisar("País creado");
//
// Tipos: texto (por defecto), area, numero, fecha, email, url, contraseña, seleccion (con
// `opciones: [{ valor, texto }]`) y casilla. `soloLectura: true` lo enseña sin dejar
// cambiarlo (p. ej. el código al editar).
//
// alEnviar recibe todos los datos y, aparte, solo lo que ha cambiado (para PATCH).
// Si lanza un error de la API, el formulario no se cierra: el mensaje sale arriba y,
// si es de un campo concreto, también debajo de ese campo.

import { el } from "./dom.js";

let contador = 0;

export function formulario({ campos, valores = {}, enviar = "Guardar", alEnviar, alCancelar }) {
  const id = ++contador;
  const errorGeneral = el("p", { class: "error-form", role: "alert", hidden: true });
  const boton = el("button", { class: "btn primario", type: "submit" }, enviar);
  const controles = {};

  const filas = campos.map((campo) => {
    const control = crearControl(campo, valores[campo.nombre], `f${id}-${campo.nombre}`);
    controles[campo.nombre] = control;
    const error = el("p", { class: "error-campo", id: `${control.id}-error`, hidden: true });
    const ayudaId = `${control.id}-ayuda`;
    const ayuda = campo.ayuda && el("p", { class: "ayuda", id: ayudaId }, campo.ayuda);
    // Los lectores de pantalla leen la ayuda y el error al llegar al campo.
    const descripcion = [ayuda && ayuda.id, error.id].filter(Boolean).join(" ");
    control.setAttribute("aria-describedby", descripcion);
    if (campo.tipo === "casilla") {
      const etiqueta = el("label", {}, control, " ", campo.etiqueta);
      return el("div", { class: "campo casilla" }, etiqueta, ayuda, error);
    }
    const etiqueta = el("label", { for: control.id }, campo.etiqueta, campo.obligatorio && " *");
    return el("div", { class: "campo" }, etiqueta, control, ayuda, error);
  });

  const form = el(
    "form",
    { class: "formulario" },
    errorGeneral,
    filas,
    el(
      "div",
      { class: "acciones" },
      alCancelar && el("button", { class: "btn", type: "button", onclick: alCancelar }, "Cancelar"),
      boton,
    ),
  );

  form.addEventListener("submit", async (evento) => {
    evento.preventDefault();
    limpiarErrores(form, errorGeneral);
    if (!form.reportValidity()) return;
    const datos = leer(campos, controles);
    const cambios = Object.fromEntries(
      Object.entries(datos).filter(([k, v]) => v !== (valores[k] ?? null)),
    );
    boton.disabled = true;
    try {
      await alEnviar(datos, cambios);
    } catch (error) {
      enseñarError(error, form, errorGeneral, controles);
    } finally {
      boton.disabled = false;
    }
  });
  return form;
}

// El mismo formulario dentro de un diálogo. Devuelve lo que devuelva alEnviar, o
// null si se cancela.
export function formularioEnDialogo({ titulo, alEnviar, ...opciones }) {
  return new Promise((resolver) => {
    let resultado = null;
    const dialogo = el("dialog", { class: "dialogo ancho" }, el("h2", {}, titulo));
    const cerrar = () => dialogo.close();
    dialogo.append(
      formulario({
        ...opciones,
        alCancelar: cerrar,
        alEnviar: async (datos, cambios) => {
          resultado = (await alEnviar(datos, cambios)) ?? true;
          cerrar();
        },
      }),
    );
    dialogo.addEventListener("close", () => {
      dialogo.remove();
      resolver(resultado);
    });
    document.body.append(dialogo);
    dialogo.showModal();
    dialogo.querySelector("input:not([readonly]), select, textarea")?.focus();
  });
}

function crearControl(campo, valor, id) {
  const comunes = {
    id,
    name: campo.nombre,
    required: campo.obligatorio,
    readOnly: campo.soloLectura,
  };
  const tipo = campo.tipo ?? "texto";
  if (tipo === "casilla") {
    const casilla = { type: "checkbox", checked: Boolean(valor), disabled: campo.soloLectura };
    return el("input", { ...comunes, ...casilla });
  }
  if (tipo === "seleccion") {
    const opciones = [
      !campo.obligatorio && el("option", { value: "" }, campo.vacio ?? "—"),
      ...campo.opciones.map((o) => {
        const elegida = String(o.valor) === String(valor ?? "");
        return el("option", { value: String(o.valor), selected: elegida }, o.texto);
      }),
    ];
    return el("select", { ...comunes, disabled: campo.soloLectura }, opciones);
  }
  if (tipo === "area") {
    const area = { rows: campo.filas ?? 3, maxLength: campo.maxlength };
    return el("textarea", { ...comunes, ...area }, valor ?? "");
  }
  const tiposHtml = {
    texto: "text",
    numero: "number",
    fecha: "date",
    email: "email",
    url: "url",
    contraseña: "password",
  };
  return el("input", {
    ...comunes,
    type: tiposHtml[tipo] ?? "text",
    value: valor ?? "",
    maxLength: campo.maxlength,
    minLength: campo.minimo,
    min: campo.min,
    max: campo.max,
    step: campo.paso,
    pattern: campo.patron,
    placeholder: campo.ejemplo,
    autocomplete: campo.autocompletar, // el gestor de contraseñas del navegador lo usa
  });
}

// Valores del formulario con su tipo: números como números, casillas como true/false
// y los campos vacíos como null (la API entiende null como "sin valor").
function leer(campos, controles) {
  const datos = {};
  for (const campo of campos) {
    const control = controles[campo.nombre];
    if (campo.tipo === "casilla") datos[campo.nombre] = control.checked;
    else if (control.value.trim() === "") datos[campo.nombre] = null;
    else if (campo.tipo === "numero") datos[campo.nombre] = Number(control.value);
    else if (campo.tipo === "seleccion" && campo.numerico) {
      datos[campo.nombre] = Number(control.value);
    }
    else datos[campo.nombre] = control.value.trim();
  }
  return datos;
}

function limpiarErrores(form, errorGeneral) {
  errorGeneral.hidden = true;
  for (const p of form.querySelectorAll(".error-campo")) p.hidden = true;
  for (const c of form.querySelectorAll("[aria-invalid]")) c.removeAttribute("aria-invalid");
}

// Error de la API: arriba siempre; y debajo de cada campo si es de validación (422).
function enseñarError(error, form, errorGeneral, controles) {
  errorGeneral.textContent = error?.message || "No se ha podido guardar";
  errorGeneral.hidden = false;
  const detalle = error?.cuerpo?.detail;
  if (!Array.isArray(detalle)) return;
  let marcados = 0;
  for (const e of detalle) {
    const control = controles[e.loc?.at(-1)];
    if (!control) continue;
    marcados++;
    control.setAttribute("aria-invalid", "true");
    const p = form.querySelector(`#${CSS.escape(control.id)}-error`);
    // api.js ya tradujo cada error como "campo: texto"; aquí basta el texto.
    const traducido = error.message.split(" · ").find((m) => m.startsWith(`${e.loc.at(-1)}: `));
    p.textContent = traducido ? traducido.slice(e.loc.at(-1).length + 2) : e.msg;
    p.hidden = false;
  }
  // Si todos los errores tienen su campo, arriba basta con avisar de que los revise.
  if (marcados === detalle.length) errorGeneral.textContent = "Revisa los campos marcados";
}
