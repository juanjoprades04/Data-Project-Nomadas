// Punto de entrada: monta el menú a partir de rutas.js y arranca el router.

import { arrancar } from "./router.js";
import { RUTAS } from "./rutas.js";

const menu = document.getElementById("menu");
const contenido = document.getElementById("contenido");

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
arrancar(contenido, marcar);
