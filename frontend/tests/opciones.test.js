// Tests de las opciones de los desplegables (secciones/profes/opciones.js).

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  asignables,
  elegibles,
  nombresDePais,
  opcionesDePrograma,
} from "../secciones/profes/opciones.js";

const IE = { id: 1, nombre: "Primaria", pais: "IE", activo: true };
const FI = { id: 2, nombre: "Primaria", pais: "FI", activo: true };
const paises = nombresDePais([{ codigo: "IE", nombre: "Irlanda" }]);

test("con un solo país basta el nombre del programa", () => {
  assert.deepEqual(opcionesDePrograma([IE], paises), [{ valor: 1, texto: "Primaria" }]);
});

test("con varios países se dice de cuál es (o su código)", () => {
  const textos = opcionesDePrograma([IE, FI], paises).map((o) => o.texto);
  assert.deepEqual(textos, ["Primaria (Irlanda)", "Primaria (FI)"]);
});

test("lo desactivado no se puede elegir, salvo si ya lo tiene", () => {
  const lista = [IE, { ...FI, activo: false }];
  assert.deepEqual(elegibles(lista, null).map((x) => x.id), [1]);
  assert.deepEqual(elegibles(lista, 2).map((x) => x.id), [1, 2]);
});

test("se asignan los recursos generales y los de su programa que aún no tiene", () => {
  const recursos = [
    { id: 1, programa_id: null },
    { id: 2, programa_id: 7 },
    { id: 3, programa_id: 8 }, // de otro programa
    { id: 4, programa_id: 7 },
  ];
  const suyos = [
    { id: 2, origen: "asignado" },
    { id: 4, origen: "paso" }, // le sale solo: se puede asignar para añadir una nota
  ];
  assert.deepEqual(asignables(recursos, suyos, 7).map((r) => r.id), [1, 4]);
});
