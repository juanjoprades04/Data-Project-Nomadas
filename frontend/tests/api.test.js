// Tests de js/api.js sin navegador: `node --test tests/*.test.js` (Node 22 o más).
// fetch y location se sustituyen por versiones de prueba.

import assert from "node:assert/strict";
import { beforeEach, test } from "node:test";

import { api, ErrorApi, mensajeDeError } from "../js/api.js";

let pedida;
function respuestaFalsa(estado, cuerpo) {
  globalThis.fetch = async (url, opciones) => {
    pedida = { url, ...opciones };
    return new Response(cuerpo === null ? null : JSON.stringify(cuerpo), {
      status: estado,
      headers: cuerpo === null ? {} : { "content-type": "application/json" },
    });
  };
}

beforeEach(() => {
  globalThis.location = { hash: "#/paises" };
});

test("los mensajes de la API se enseñan tal cual", () => {
  const cuerpo = { detail: "No se puede borrar: está en uso" };
  assert.equal(mensajeDeError(409, cuerpo), "No se puede borrar: está en uso");
});

test("los errores de validación se traducen y dicen el campo", () => {
  const cuerpo = {
    detail: [
      { type: "missing", loc: ["body", "nombre"], msg: "Field required" },
      { type: "string_pattern_mismatch", loc: ["body", "codigo"], msg: "String should match" },
    ],
  };
  assert.equal(
    mensajeDeError(422, cuerpo),
    "nombre: es obligatorio · codigo: no tiene el formato correcto",
  );
});

test("sin detalle, un mensaje según el código", () => {
  assert.equal(mensajeDeError(403, null), "No tienes permiso para hacer esto");
  assert.equal(mensajeDeError(502, null), "Error del servidor. Inténtalo de nuevo en un momento");
});

test("get manda los filtros con valor y devuelve el JSON", async () => {
  respuestaFalsa(200, [{ codigo: "IE" }]);
  const paises = await api.get("/paises", { pais: "IE", estado: "", programa_id: null });
  assert.deepEqual(paises, [{ codigo: "IE" }]);
  assert.equal(pedida.url, "/api/paises?pais=IE");
  assert.equal(pedida.credentials, "same-origin");
});

test("post manda JSON y un 204 devuelve null", async () => {
  respuestaFalsa(204, null);
  assert.equal(await api.post("/paises", { codigo: "FI" }), null);
  assert.equal(pedida.method, "POST");
  assert.equal(pedida.headers["Content-Type"], "application/json");
  assert.equal(pedida.body, '{"codigo":"FI"}');
});

test("un error lanza ErrorApi con su estado y mensaje", async () => {
  respuestaFalsa(409, { detail: "Ya existe un país con ese código" });
  await assert.rejects(api.post("/paises", {}), (e) => {
    assert.ok(e instanceof ErrorApi);
    assert.equal(e.estado, 409);
    assert.equal(e.message, "Ya existe un país con ese código");
    return true;
  });
});

test("sin sesión lleva al login recordando dónde estaba", async () => {
  respuestaFalsa(401, { detail: "No has iniciado sesión o tu sesión ha caducado" });
  await assert.rejects(api.get("/paises"), ErrorApi);
  assert.equal(location.hash, "#/login?volver=%2Fpaises");
});

test("sin conexión, un mensaje claro", async () => {
  globalThis.fetch = async () => {
    throw new TypeError("fetch failed");
  };
  await assert.rejects(api.get("/paises"), (e) => e.estado === 0 && /conectar/.test(e.message));
});
