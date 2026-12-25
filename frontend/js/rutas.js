// Lista de secciones de la pantalla de gestión. UNA LÍNEA POR SECCIÓN.
//
// - ruta:   la URL tras el #. Lo que va con ":" es un parámetro (#/profes/:id).
// - titulo: lo que sale en el menú y en la pestaña del navegador.
// - grupo:  bajo qué apartado del menú sale. Sin grupo, no sale en el menú
//           (p. ej. la ficha de una profe, a la que se llega desde el listado).
// - cargar: el módulo de la sección (secciones/<carpeta>/<carpeta>.js). Se carga solo
//           al entrar en ella, así un error en una sección no rompe las demás.
//
// Cada sección exporta `montar(contenedor, params)`; ver frontend/README.md.

const seccion = (carpeta) => import(`../secciones/${carpeta}/${carpeta}.js`);

export const RUTAS = [
  { ruta: "/", titulo: "Inicio", cargar: () => seccion("inicio") },

  // Configuración
  { ruta: "/paises", titulo: "Países", grupo: "Configuración", cargar: () => seccion("paises") },
  { ruta: "/programas", titulo: "Programas", grupo: "Configuración", cargar: () => seccion("programas") },
  { ruta: "/programas/:id", titulo: "Recorrido", cargar: () => seccion("programa") },
  { ruta: "/programas/:id/pasos/:paso", titulo: "Paso", cargar: () => seccion("paso") },
  { ruta: "/tipos-documento", titulo: "Tipos de documento", grupo: "Configuración", cargar: () => seccion("tipos-documento") },
  { ruta: "/recursos", titulo: "Recursos del aula", grupo: "Configuración", cargar: () => seccion("recursos") },
];
