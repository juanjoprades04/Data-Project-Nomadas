// Activar la cuenta (pública): la página que abre el enlace de invitación,
// #/activar?codigo=…  Se elige la contraseña y se entra ya con sesión.
//
// También sirve para cambiar de contraseña con un enlace nuevo: las sesiones abiertas
// con la anterior se cierran (lo hace la API).

import { activar, inicioDe } from "../../js/sesion.js";
import { avisar } from "../../js/ui/avisos.js";
import { el } from "../../js/ui/dom.js";
import { formulario } from "../../js/ui/formulario.js";

const MINIMO = 10; // el mismo que exige la API

export function montar(contenedor, params) {
  const tarjeta = el(
    "div",
    { class: "tarjeta-acceso" },
    el("p", { class: "marca" }, "Profes Nómadas"),
    el("h1", {}, "Elige tu contraseña"),
  );
  contenedor.append(tarjeta);

  if (!params.codigo) {
    tarjeta.append(
      el("p", { class: "error-form" }, "Al enlace le falta el código: cópialo entero."),
    );
    return;
  }

  tarjeta.append(
    el("p", { class: "sub" }, `Con ella entrarás desde ahora. Mínimo ${MINIMO} caracteres.`),
    formulario({
      campos: [
        {
          nombre: "password",
          etiqueta: "Contraseña",
          tipo: "contraseña",
          obligatorio: true,
          minimo: MINIMO,
          autocompletar: "new-password",
          ayuda: "Mejor una frase que una palabra: es más fácil de recordar y más segura.",
        },
        {
          nombre: "repetida",
          etiqueta: "Repite la contraseña",
          tipo: "contraseña",
          obligatorio: true,
          autocompletar: "new-password",
        },
      ],
      enviar: "Activar y entrar",
      alEnviar: async ({ password, repetida }) => {
        if (password !== repetida) throw new Error("Las dos contraseñas no coinciden");
        const yo = await activar(params.codigo, password);
        avisar("Cuenta activada");
        location.hash = `#${inicioDe(yo)}`;
      },
    }),
    el(
      "p",
      { class: "sub pie" },
      "El enlace sirve una sola vez y caduca a los 7 días. Si ya lo usaste, ",
      el("a", { href: "#/login" }, "entra con tu contraseña"),
      ".",
    ),
  );
}
