# frontend

Pantalla de gestión de Profes Nómadas (todo lo que el equipo configura y sigue de las
profes) y vista de la profesora (lo que ve cada profe al entrar). Las dos comparten la
pantalla de entrar: cada uno llega a lo suyo según su rol.

HTML, CSS y JavaScript del navegador, **sin dependencias ni build**: lo que hay en esta
carpeta es lo que se sirve. Toda la comunicación con la base de datos pasa por la API
(`/api/...`); el front nunca habla con Postgres.

## Arrancar

```bash
docker compose up --build        # desde la raíz del repo
# Pantalla de gestión: http://localhost:3000
# API y su documentación: http://localhost:8080/docs
```

Para entrar hace falta una cuenta activada. La primera administradora viene en los datos
de ejemplo; su enlace de activación se saca desde la terminal:

```bash
docker compose exec api python -m app.invitar admin@example.com
# Abre el enlace que imprime, elige la contraseña y ya estás dentro.
```

Al resto se le invita desde la pantalla de gestión (secciones Equipo y Profes), que genera
el enlace para copiarlo y pasárselo.

Los cambios en `frontend/` se ven tras volver a construir (`docker compose up --build web`).
El panel de la semana 1 sigue en `http://localhost:3000/antiguo/` como referencia hasta
que exista la sección Profes.

## Estructura

| Fichero o carpeta | Para qué | Quién lo toca |
|---|---|---|
| `index.html` | La única página: menú lateral y hueco para la sección | Hugo (cambios por PR) |
| `js/rutas.js` | La lista de secciones: **una línea por sección** | Cada uno añade la suya |
| `js/router.js` | Lee la URL (`#/paises`, `#/profes/:id`) y monta la sección | Hugo |
| `js/main.js` | Arma el menú a partir de `rutas.js` | Hugo |
| `js/api.js` | **Todas** las llamadas a la API y sus errores | Hugo (cambios por PR) |
| `js/sesion.js` | Quién ha entrado y con qué rol; entrar, activar y salir | Hugo (cambios por PR) |
| `js/ui/` | Componentes comunes (tabla, formulario, avisos…) | Hugo (cambios por PR) |
| `secciones/<seccion>/` | Una carpeta por sección de la pantalla de gestión | Su responsable |
| `secciones/login/`, `secciones/activar/` | Entrar y activar la cuenta (públicas) | Hugo |
| `profesora/` | La vista de la profesora (`#/mi`). Hoy, una página provisional | Pablo |
| `css/` | Estilos comunes, un fichero por componente | Hugo (cambios por PR) |
| `tests/` | Tests en Node, sin navegador | Quien añada lógica que probar |
| `antiguo/` | Panel de la semana 1 (se borra con la sección Profes) | Nadie |

Si necesitas cambiar algo común (`js/ui/`, `api.js`, estilos), pídelo o abre un PR
aparte: así nadie se pisa.

## Añadir una sección

La sección **Países** (`secciones/paises/paises.js`) es el ejemplo completo: cópiala.

1. Crea la carpeta y el módulo con el mismo nombre: `secciones/programas/programas.js`.
2. Exporta `montar(contenedor, params)`. `contenedor` es el hueco de la página;
   `params` trae lo que va con `:` en la ruta y lo que va tras `?` en la URL.

   ```js
   import { api } from "../../js/api.js";
   import { avisarError } from "../../js/ui/avisos.js";
   import { el } from "../../js/ui/dom.js";
   import { tabla } from "../../js/ui/tabla.js";

   export async function montar(contenedor, params) {
     contenedor.append(el("div", { class: "cabecera" }, el("h1", {}, "Programas")));
     try {
       const programas = await api.get("/programas", { pais: params.pais });
       contenedor.append(tabla({
         filas: programas,
         columnas: [{ titulo: "Nombre", valor: (p) => p.nombre, ordenar: (p) => p.nombre }],
       }));
     } catch (error) {
       avisarError(error);
     }
   }
   ```

3. Añade su línea en `js/rutas.js`. Con `grupo` sale en el menú; sin él, no (por
   ejemplo, la ficha de una profe, a la que se llega desde el listado). Toda sección
   pide sesión salvo las marcadas `publica: true`, y las de la vista de la profesora
   llevan `paraProfe: true`:

   ```js
   { ruta: "/programas", titulo: "Programas", grupo: "Configuración", cargar: () => seccion("programas") },
   { ruta: "/programas/:id", titulo: "Programa", cargar: () => seccion("programa") },
   ```

4. Si la sección arranca algo que hay que parar al salir (un temporizador), `montar`
   puede devolver una función: se llama al cambiar de sección.

Una sección grande puede repartirse en varios ficheros dentro de su carpeta (por
ejemplo `profes/profes.js` para el listado y `profes/ficha.js` para la ficha).

## Sesión y roles

No hay que hacer nada para que una sección tenga login: el router comprueba la sesión
antes de montarla y `api.js` lleva a la pantalla de entrar si caduca. Cada uno va a lo
suyo: una profe solo ve las rutas `paraProfe` y el equipo nunca las ve.

Hay tres roles: `admin` (todo), `orientadora` (ve todo y gestiona a las profes, pero
solo lee la configuración) y `profe`. Si una sección tiene botones que la orientadora
no puede usar, escóndelos con `esAdmin` (Países es el ejemplo):

```js
import { esAdmin, usuario } from "../../js/sesion.js";

const puedeCambiar = esAdmin(await usuario());   // usuario(): { tipo, id, nombre, email, rol }
const botonNuevo = el("button", { class: "btn primario", onclick: crear }, "+ Nuevo");
el("div", { class: "cabecera" }, titulo, puedeCambiar && botonNuevo);   // el() se salta los false
```

Esconder un botón es solo comodidad: **quien manda es la API**, que responde 403 a lo que
el rol no permite aunque alguien lo fuerce.

## Componentes comunes

Cada fichero explica su uso en el comentario de arriba.

| Módulo | Qué hace |
|---|---|
| `js/api.js` | `api.get / post / put / patch / borrar / subir / url`. Lanza `ErrorApi` con el mensaje en castellano |
| `js/sesion.js` | `await usuario()`, `esAdmin(yo)`, `salir()` |
| `js/ui/dom.js` | `el(etiqueta, props, ...hijos)`: crea elementos metiendo los datos como texto |
| `js/ui/tabla.js` | `tabla({ columnas, filas, vacio, alPulsar })`: ordenable, filas que se abren con ratón o teclado |
| `js/ui/formulario.js` | `formularioEnDialogo({ titulo, campos, valores, alEnviar })`: crear y editar, con los errores de la API junto a su campo |
| `js/ui/confirmar.js` | `await confirmar({ titulo, mensaje, aceptar, peligro })`: antes de borrar |
| `js/ui/avisos.js` | `avisar("Guardado")` y `avisarError(error)` |
| `js/ui/chips.js` | `chip("pausada")`: etiqueta de color para cualquier estado de la API |

## Reglas

- **Nada de `fetch` en las secciones**: siempre `api.js`. Así el login, los errores y la
  sesión caducada se tratan igual en todas.
- **Nada de `innerHTML` con datos**: pinta con `el()`. Si un nombre trae `<script>`, con
  `el()` se ve como texto; con `innerHTML` se ejecutaría.
- **Errores siempre a la vista**: cualquier `catch` termina en `avisarError(error)` o en el
  formulario. La API ya da el mensaje en castellano («No se puede borrar: está en uso»).
- **Antes de borrar, `confirmar`.**
- **Usa los componentes comunes**, para que todas las secciones se vean y funcionen igual.
- **Solo el código de la profe** (P0005) en listados y analítica; los datos personales van
  aparte, en su ficha.

## Comprobar antes del PR

```bash
cd frontend
find . -name '*.js' -print0 | xargs -0 -n1 node --check   # sintaxis (Node 22)
node --test tests/*.test.js                               # tests
```

Es lo mismo que hace la CI (job `frontend`). Y prueba tu sección a mano tras
`docker compose up --build`: crear, editar, borrar y qué pasa cuando la API da error.

## Más adelante

- **Vista de la profesora**: Pablo sustituye la página provisional de `profesora/` por
  la de verdad, con la API `/mi/...`.
- **Sin nginx**: FastAPI servirá esta carpeta tal cual. Como el front solo usa rutas
  relativas y `/api`, las secciones tampoco cambian.
