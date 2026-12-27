// Todas las llamadas a la API pasan por aquí: ninguna sección usa fetch directamente.
//
//   import { api } from "../../js/api.js";
//   const paises = await api.get("/paises");
//   await api.post("/paises", { codigo: "FI", nombre: "Finlandia" });
//   await api.patch(`/paises/${codigo}`, { activo: false });
//   await api.borrar(`/paises/${codigo}`);
//
// Si algo falla se lanza un ErrorApi con un mensaje en castellano listo para enseñar
// (p. ej. "No se puede borrar: está en uso"). La API va por el mismo origen (/api),
// así que la cookie de sesión viaja sola y no hace falta CORS.

const BASE = "/api";

export class ErrorApi extends Error {
  constructor(estado, mensaje, cuerpo = null) {
    super(mensaje);
    this.name = "ErrorApi";
    this.estado = estado; // 0 = sin conexión
    this.cuerpo = cuerpo;
  }
}

// Mensajes de validación de FastAPI (vienen en inglés) traducidos por tipo de error.
const VALIDACION = {
  missing: () => "es obligatorio",
  string_too_short: (c) =>
    c?.min_length > 1 ? `necesita al menos ${c.min_length} caracteres` : "no puede estar vacío",
  string_too_long: (c) => `admite como mucho ${c?.max_length} caracteres`,
  string_pattern_mismatch: () => "no tiene el formato correcto",
  int_parsing: () => "tiene que ser un número entero",
  float_parsing: () => "tiene que ser un número",
  bool_parsing: () => "tiene que ser sí o no",
  date_parsing: () => "no es una fecha válida",
  date_from_datetime_parsing: () => "no es una fecha válida",
  uuid_parsing: () => "no es un identificador válido",
  literal_error: () => "no es una de las opciones permitidas",
  enum: () => "no es una de las opciones permitidas",
  greater_than: (c) => `tiene que ser mayor que ${c?.gt}`,
  greater_than_equal: (c) => `tiene que ser ${c?.ge} o más`,
  less_than_equal: (c) => `tiene que ser ${c?.le} o menos`,
};

// Texto que se enseña para una respuesta con error.
export function mensajeDeError(estado, cuerpo) {
  const detalle = cuerpo?.detail;
  if (typeof detalle === "string") return detalle;
  if (Array.isArray(detalle) && detalle.length) {
    return detalle
      .map((e) => {
        const campo = (e.loc ?? []).filter((p) => !["body", "query", "path"].includes(p)).join(".");
        const texto = VALIDACION[e.type]?.(e.ctx) ?? e.msg;
        return campo ? `${campo}: ${texto}` : texto;
      })
      .join(" · ");
  }
  if (estado === 401) return "Tu sesión ha caducado: vuelve a entrar";
  if (estado === 403) return "No tienes permiso para hacer esto";
  if (estado === 404) return "No se ha encontrado";
  if (estado >= 500) return "Error del servidor. Inténtalo de nuevo en un momento";
  return `Error ${estado}`;
}

// ?a=1&b=2 sin los valores vacíos (un filtro sin elegir no se manda).
function consulta(params) {
  const limpios = Object.entries(params ?? {}).filter(([, v]) => v != null && v !== "");
  return limpios.length ? `?${new URLSearchParams(limpios)}` : "";
}

async function pedir(metodo, ruta, { datos, formulario, params } = {}) {
  const opciones = {
    method: metodo,
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  };
  if (formulario) {
    opciones.body = formulario; // FormData: el navegador pone el Content-Type con el boundary
  } else if (datos !== undefined) {
    opciones.headers["Content-Type"] = "application/json";
    opciones.body = JSON.stringify(datos);
  }

  let respuesta;
  try {
    respuesta = await fetch(BASE + ruta + consulta(params), opciones);
  } catch {
    throw new ErrorApi(0, "No se puede conectar con el servidor. ¿Está arrancado?");
  }

  const esJson = respuesta.headers.get("content-type")?.includes("application/json");
  let cuerpo = null;
  if (respuesta.status !== 204) cuerpo = esJson ? await respuesta.json() : await respuesta.text();
  if (respuesta.ok) return cuerpo;

  if (respuesta.status === 401) irAlLogin();
  const mensaje = mensajeDeError(respuesta.status, esJson ? cuerpo : null);
  throw new ErrorApi(respuesta.status, mensaje, cuerpo);
}

// Sin sesión (o caducada): a la pantalla de entrar, recordando dónde estaba.
function irAlLogin() {
  globalThis.dispatchEvent?.(new Event("pn:sin-sesion"));
  const actual = location.hash.slice(1) || "/";
  if (!actual.startsWith("/login")) location.hash = `#/login?volver=${encodeURIComponent(actual)}`;
}

export const api = {
  get: (ruta, params) => pedir("GET", ruta, { params }),
  post: (ruta, datos) => pedir("POST", ruta, { datos }),
  put: (ruta, datos) => pedir("PUT", ruta, { datos }),
  patch: (ruta, datos) => pedir("PATCH", ruta, { datos }),
  borrar: (ruta) => pedir("DELETE", ruta),
  // Subir ficheros: formulario es un FormData con el fichero y los demás campos.
  subir: (ruta, formulario) => pedir("POST", ruta, { formulario }),
  // Para descargas: la URL se pone en un <a href> y la cookie viaja sola.
  url: (ruta) => BASE + ruta,
};
