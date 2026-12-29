// Quién ha entrado. Se pregunta una vez a la API (/auth/yo) y se recuerda hasta salir
// o hasta que la sesión caduque.
//
//   import { usuario, esAdmin } from "../../js/sesion.js";
//   const yo = await usuario();          // { tipo, id, nombre, email, rol }
//   if (esAdmin(yo)) cabecera.append(botonNuevo);   // la orientadora no lo ve
//
// La API es quien manda: ocultar un botón es solo comodidad. Aunque alguien lo
// fuerce, la API responde 403 a lo que su rol no permite.

import { api } from "./api.js";

let actual = null; // promesa con el usuario, o null si aún no se ha preguntado

export function usuario() {
  actual ??= api.get("/auth/yo").catch((error) => {
    actual = null;
    if (error.estado === 401) return null; // api.js ya lleva a la pantalla de entrar
    throw error;
  });
  return actual;
}

export async function entrar(email, password) {
  const yo = await api.post("/auth/login", { email, password });
  actual = Promise.resolve(yo);
  return yo;
}

export async function activar(codigo, password) {
  const yo = await api.post("/auth/activar", { codigo, password });
  actual = Promise.resolve(yo);
  return yo;
}

export async function salir() {
  try {
    await api.post("/auth/logout");
  } finally {
    actual = null;
    location.hash = "#/login";
  }
}

export const esAdmin = (yo) => yo?.rol === "admin";

// Adónde va cada uno al entrar: el equipo a la gestión, la profe a su vista.
export const inicioDe = (yo) => (yo?.rol === "profe" ? "/mi" : "/");

// Si la API dice que la sesión ha caducado, se olvida el usuario recordado.
globalThis.addEventListener?.("pn:sin-sesion", () => {
  actual = null;
});
