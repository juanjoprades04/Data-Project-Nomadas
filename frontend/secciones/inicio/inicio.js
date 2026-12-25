// Inicio de la pantalla de gestión. De momento, una bienvenida con las secciones;
// más adelante puede enseñar el resumen de la analítica.

import { RUTAS } from "../../js/rutas.js";

export function montar(contenedor) {
  const secciones = RUTAS.filter((r) => r.grupo);
  contenedor.innerHTML = `
    <div class="cabecera">
      <div>
        <h1>Pantalla de gestión</h1>
        <p class="sub">Todo lo que se configura y se sigue de las profes, en un solo sitio.</p>
      </div>
    </div>
    <ul class="secciones"></ul>
  `;
  const lista = contenedor.querySelector(".secciones");
  if (secciones.length === 0) {
    lista.outerHTML = "<p class='sub'>Todavía no hay secciones.</p>";
    return;
  }
  for (const s of secciones) {
    const li = document.createElement("li");
    const a = document.createElement("a");
    a.href = `#${s.ruta}`;
    a.textContent = `${s.grupo} · ${s.titulo}`;
    li.append(a);
    lista.append(li);
  }
}
