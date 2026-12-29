// Pantalla de entrar (pública). Igual para el equipo y para las profes: cada uno
// entra con su email y la contraseña que eligió al activar su cuenta.
//
// Tras entrar vuelve a donde estaba (?volver=/paises) o al inicio de su rol.

import { entrar, inicioDe, usuario } from "../../js/sesion.js";
import { el } from "../../js/ui/dom.js";
import { formulario } from "../../js/ui/formulario.js";

export async function montar(contenedor, params) {
  // Si ya hay sesión, no tiene sentido pedir la contraseña otra vez.
  const yo = await usuario().catch(() => null);
  if (yo) {
    location.hash = `#${destino(params.volver, yo)}`;
    return;
  }

  contenedor.append(
    el(
      "div",
      { class: "tarjeta-acceso" },
      el("p", { class: "marca" }, "Profes Nómadas"),
      el("h1", {}, "Entrar"),
      el("p", { class: "sub" }, "Con tu email y tu contraseña."),
      formulario({
        campos: [
          {
            nombre: "email",
            etiqueta: "Email",
            tipo: "email",
            obligatorio: true,
            autocompletar: "username",
          },
          {
            nombre: "password",
            etiqueta: "Contraseña",
            tipo: "contraseña",
            obligatorio: true,
            autocompletar: "current-password",
          },
        ],
        enviar: "Entrar",
        alEnviar: async ({ email, password }) => {
          const conectado = await entrar(email, password);
          location.hash = `#${destino(params.volver, conectado)}`;
        },
      }),
      el(
        "p",
        { class: "sub pie" },
        "¿Aún no tienes contraseña o la has olvidado? Pide a tu administradora un enlace ",
        "de activación.",
      ),
    ),
  );
}

// Solo rutas internas ("/paises"): un ?volver= manipulado no puede sacar de la página.
function destino(volver, yo) {
  const interna = typeof volver === "string" && /^\/(?!\/)/.test(volver);
  if (!interna || volver.startsWith("/login") || volver.startsWith("/activar")) return inicioDe(yo);
  // Una profe no va a la gestión aunque la URL lo pida.
  if (yo.rol === "profe" && !volver.startsWith("/mi")) return inicioDe(yo);
  return volver;
}
