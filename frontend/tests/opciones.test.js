// Tests de las opciones de los desplegables (secciones/profes/opciones.js).

import assert from "node:assert/strict";
import { test } from "node:test";

import { elegibles, nombresDePais, opcionesDePrograma } from "../secciones/profes/opciones.js";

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
