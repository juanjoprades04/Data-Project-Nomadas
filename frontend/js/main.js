// Punto de entrada: monta el menú a partir de rutas.js, enseña quién ha entrado y
// arranca el router.

import { arrancar } from "./router.js";
import { RUTAS } from "./rutas.js";
import { salir, usuario } from "./sesion.js";
import { el } from "./ui/dom.js";

const menu = document.getElementById("menu");
const contenido = document.getElementById("contenido");
const cajaUsuario = document.getElementById("usuario");
const ROLES = { admin: "Administradora", orientadora: "Orientadora", profe: "Profe" };

function pintarMenu() {
  menu.replaceChildren();
  let grupoActual = null;
  for (const r of RUTAS.filter((r) => r.ruta === "/" || r.grupo)) {
    if (r.grupo && r.grupo !== grupoActual) {
      grupoActual = r.grupo;
      const titulo = document.createElement("div");
      titulo.className = "grupo";
      titulo.textContent = r.grupo;
      menu.append(titulo);
    }
    const enlace = document.createElement("a");
    enlace.href = `#${r.ruta}`;
    enlace.textContent = r.titulo;
    enlace.dataset.ruta = r.ruta;
    menu.append(enlace);
  }
}

// Nombre, rol y "Salir" abajo del menú.
async function pintarUsuario() {
  const yo = await usuario().catch(() => null);
  cajaUsuario.hidden = !yo;
  if (!yo) return;
  cajaUsuario.replaceChildren(
    el("span", { class: "nombre" }, yo.nombre ?? yo.email),
    el("span", { class: "rol" }, ROLES[yo.rol] ?? yo.rol),
    el("button", { class: "btn pequeno", onclick: salir }, "Salir"),
  );
}

// En cada cambio de URL: las pantallas públicas van sin menú; la vista de la
// profesora, sin el menú de gestión pero con su nombre y "Salir"; el resto lleva el
// menú marcado y el usuario.
function alCambiar(ruta) {
  document.body.classList.toggle("publica", Boolean(ruta?.publica));
  document.body.classList.toggle("vista-profe", Boolean(ruta?.paraProfe));
  if (ruta?.publica) return;
  marcar(ruta);
  pintarUsuario();
}

// Marca en el menú la sección en la que se está (o su apartado: /profes/:id -> Profes).
function marcar(ruta) {
  const actual = ruta?.ruta ?? "";
  for (const a of menu.querySelectorAll("a")) {
    const r = a.dataset.ruta;
    const activa = r === actual || (r !== "/" && actual.startsWith(`${r}/`));
    if (activa) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
}

// "Ir al contenido" no puede ser un enlace normal: cambiaría el # de la URL y el router
// lo tomaría por una sección.
document.querySelector(".saltar").addEventListener("click", (evento) => {
  evento.preventDefault();
  contenido.focus();
});

pintarMenu();
arrancar(contenido, alCambiar);
