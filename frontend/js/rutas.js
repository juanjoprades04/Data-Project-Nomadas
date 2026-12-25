// Lista de secciones de la pantalla de gestión. UNA LÍNEA POR SECCIÓN.
//
// - ruta:   la URL tras el #. Lo que va con ":" es un parámetro (#/profes/:id).
// - titulo: lo que sale en el menú y en la pestaña del navegador.
// - grupo:  bajo qué apartado del menú sale. Sin grupo, no sale en el menú
//           (p. ej. la ficha de una profe, a la que se llega desde el listado).
// - cargar: el módulo de la sección. Se carga solo al entrar en ella, así un error
//           en una sección no rompe las demás.
//
// Cada sección exporta `montar(contenedor, params)`; ver frontend/README.md.

export const RUTAS = [
  { ruta: "/", titulo: "Inicio", cargar: () => import("../secciones/inicio/inicio.js") },
];
