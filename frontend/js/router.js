// Navegación por la URL: #/paises, #/profes/P0005… Cada cambio de URL pinta la
// sección que toca en el hueco de la página. Con el # el servidor siempre sirve
// index.html y el botón "atrás" del navegador funciona sin hacer nada más.

import { RUTAS } from "./rutas.js";
import { inicioDe, usuario } from "./sesion.js";

// "/profes/:id" -> expresión regular con un grupo por parámetro.
function patron(ruta) {
  const nombres = [];
  const re = ruta.replace(/:([a-z_]+)/gi, (_, nombre) => {
    nombres.push(nombre);
    return "([^/]+)";
  });
  return { re: new RegExp(`^${re}$`), nombres };
}

const COMPILADAS = RUTAS.map((r) => ({ ...r, ...patron(r.ruta) }));

// La ruta y los parámetros de la URL actual. La parte tras "?" va también a params.
export function rutaActual() {
  const [camino, consulta = ""] = (location.hash.slice(1) || "/").split("?");
  for (const r of COMPILADAS) {
    const m = camino.match(r.re);
    if (m) {
      const params = Object.fromEntries(new URLSearchParams(consulta));
      r.nombres.forEach((n, i) => (params[n] = decodeURIComponent(m[i + 1])));
      return { ruta: r, params };
    }
  }
  return { ruta: null, params: {} };
}

export function ir(hash) {
  location.hash = hash;
}

let desmontar = null;
let turno = 0; // si la URL cambia mientras se carga una sección, esa carga se abandona

// Pinta la sección de la URL. Si la sección devuelve una función, se llama al salir
// (para parar temporizadores, etc.).
export async function pintar(contenedor, alCambiar) {
  const mio = ++turno;
  const { ruta, params } = rutaActual();
  if (typeof desmontar === "function") desmontar();
  desmontar = null;
  contenedor.replaceChildren();
  alCambiar?.(ruta);
  if (!ruta) {
    contenedor.innerHTML = "<h1>Página no encontrada</h1><p><a href='#/'>Volver al inicio</a></p>";
    return;
  }
  document.title = `${ruta.titulo} · Profes Nómadas`;
  try {
    // Las secciones necesitan sesión salvo las públicas (entrar, activar la cuenta).
    if (!ruta.publica) {
      const yo = await usuario();
      if (mio !== turno || !yo) return; // sin sesión, api.js ya lleva a entrar
      // Cada uno a lo suyo: la gestión no es para las profes ni la vista de la
      // profesora para el equipo. Ver inicioDe() en sesion.js.
      if ((yo.rol === "profe") !== Boolean(ruta.paraProfe)) {
        location.hash = `#${inicioDe(yo)}`;
        return;
      }
    }
    const modulo = await ruta.cargar();
    if (mio !== turno) return;
    desmontar = await modulo.montar(contenedor, params);
  } catch (error) {
    console.error(error);
    contenedor.innerHTML = "<h1>No se ha podido cargar esta sección</h1>";
    const detalle = document.createElement("p");
    detalle.className = "sub";
    detalle.textContent = error.message;
    contenedor.append(detalle);
  }
  contenedor.focus({ preventScroll: true });
}

export function arrancar(contenedor, alCambiar) {
  window.addEventListener("hashchange", () => pintar(contenedor, alCambiar));
  pintar(contenedor, alCambiar);
}
