// Lista de secciones de la pantalla de gestión. UNA LÍNEA POR SECCIÓN.
//
// - ruta:   la URL tras el #. Lo que va con ":" es un parámetro (#/profes/:id).
// - titulo: lo que sale en el menú y en la pestaña del navegador.
// - publica: true si se abre sin sesión (solo entrar y activar la cuenta).
// - paraProfe: true si es de la vista de la profesora. Solo la ven las profes, y
//           las profes solo ven estas: el router lleva a cada uno a lo suyo.
// - grupo:  bajo qué apartado del menú sale. Sin grupo, no sale en el menú
//           (p. ej. la ficha de una profe, a la que se llega desde el listado).
// - cargar: el módulo de la sección (secciones/<carpeta>/<carpeta>.js). Se carga solo
//           al entrar en ella, así un error en una sección no rompe las demás.
//
// Cada sección exporta `montar(contenedor, params)`; ver frontend/README.md.

const seccion = (carpeta) => import(`../secciones/${carpeta}/${carpeta}.js`);
const profesora = (fichero) => import(`../profesora/${fichero}.js`);

export const RUTAS = [
  { ruta: "/login", titulo: "Entrar", publica: true, cargar: () => seccion("login") },
  { ruta: "/activar", titulo: "Activar cuenta", publica: true, cargar: () => seccion("activar") },
  { ruta: "/", titulo: "Inicio", cargar: () => seccion("inicio") },

  // Vista de la profesora
  { ruta: "/mi", titulo: "Mi recorrido", paraProfe: true, cargar: () => profesora("profesora") },

  // Configuración
  { ruta: "/paises", titulo: "Países", grupo: "Configuración", cargar: () => seccion("paises") },
];
