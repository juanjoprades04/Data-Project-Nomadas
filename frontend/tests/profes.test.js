// Tests de los filtros del listado de profes (secciones/profes/filtros.js).

import assert from "node:assert/strict";
import { test } from "node:test";

import { filtrar, urgencia, urlListado } from "../secciones/profes/filtros.js";

const PROFES = [
  { codigo: "P0001", programa_nombre: "Crèche", paso: "Entrevistas", ritmo: "parado" },
  { codigo: "P0002", programa_nombre: "Primaria", paso: "Papeles", ritmo: "normal" },
  { codigo: "P0010", programa_nombre: "Primaria", paso: null, ritmo: null },
];
const codigos = (filtros) => filtrar(PROFES, filtros).map((p) => p.codigo);

test("sin filtros salen todas", () => {
  assert.deepEqual(codigos({}), ["P0001", "P0002", "P0010"]);
});

test("el ritmo deja fuera a las que no lo tienen", () => {
  assert.deepEqual(codigos({ ritmo: "normal" }), ["P0002"]);
});

test("el buscador mira código, programa y paso, sin tildes ni mayúsculas", () => {
  assert.deepEqual(codigos({ buscar: " p0010 " }), ["P0010"]);
  assert.deepEqual(codigos({ buscar: "CRECHE" }), ["P0001"]);
  assert.deepEqual(codigos({ buscar: "papel" }), ["P0002"]);
  assert.deepEqual(codigos({ buscar: "null" }), []);
});

test("el ritmo y el buscador se combinan", () => {
  assert.deepEqual(codigos({ ritmo: "parado", buscar: "primaria" }), []);
});

test("la urgencia pone primero a las paradas y deja null sin ritmo", () => {
  assert.ok(urgencia({ ritmo: "parado" }) < urgencia({ ritmo: "mas_lento" }));
  assert.ok(urgencia({ ritmo: "mas_lento" }) < urgencia({ ritmo: "normal" }));
  assert.equal(urgencia({ ritmo: null }), null);
});

test("la URL lleva solo los filtros puestos", () => {
  assert.equal(urlListado({ pais: "", ritmo: "" }), "#/profes");
  assert.equal(urlListado({ pais: "IE", buscar: "a&b" }), "#/profes?pais=IE&buscar=a%26b");
});
