// Tests de secciones/configuracion/datos.js: `node --test tests/*.test.js`.

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  avisoAlBorrarPaso,
  codigoDesde,
  conCodigo,
  mover,
} from "../secciones/configuracion/datos.js";

test("el código sale del nombre, sin tildes, espacios ni símbolos", () => {
  assert.equal(codigoDesde("Solicitud Teaching Council"), "solicitud_teaching_council");
  assert.equal(codigoDesde("  Crèche (Año 1) "), "creche_ano_1");
  assert.match(codigoDesde("a ".repeat(80)), /^[a-z0-9_]{1,50}$/);
});

test("si se escribe un código, se respeta", () => {
  assert.equal(conCodigo({ nombre: "Primaria", codigo: "pri" }).codigo, "pri");
  assert.equal(conCodigo({ nombre: "Primaria", codigo: null }).codigo, "primaria");
});

test("subir y bajar intercambian con el vecino, sin tocar la lista original", () => {
  const ids = [10, 20, 30];
  assert.deepEqual(mover(ids, 20, -1), [20, 10, 30]);
  assert.deepEqual(mover(ids, 20, 1), [10, 30, 20]);
  assert.deepEqual(ids, [10, 20, 30]);
});

test("en los extremos el orden no cambia", () => {
  assert.deepEqual(mover([10, 20], 10, -1), [10, 20]);
  assert.deepEqual(mover([10, 20], 20, 1), [10, 20]);
});

test("al borrar un paso se avisa de las dependencias en los dos sentidos", () => {
  const dependencias = [
    { paso_id: 2, paso: "Solicitud", requiere_paso_id: 1, requiere: "Papeles" },
    { paso_id: 3, paso: "Espera", requiere_paso_id: 2, requiere: "Solicitud" },
  ];
  const aviso = avisoAlBorrarPaso({ id: 2 }, dependencias);
  assert.match(aviso, /depender de: Papeles\./);
  assert.match(aviso, /esperar a este paso: Espera\./);
  assert.doesNotMatch(avisoAlBorrarPaso({ id: 9 }, dependencias), /Papeles|Espera/);
});
