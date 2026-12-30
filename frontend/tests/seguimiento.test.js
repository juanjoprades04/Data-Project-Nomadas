// Tests de las reglas de los eventos (secciones/profes/eventos.js) y de las fechas.

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  contarHechos,
  estaBloqueado,
  idsCorregidos,
  limpiarFecha,
  siguienteEstado,
  ultimosPorPaso,
} from "../secciones/profes/eventos.js";
import { fecha, hoy } from "../secciones/profes/fechas.js";

// Como los da la API: del más reciente al más antiguo.
const EVENTOS = [
  { id: 3, paso_id: 1, nota: "Corrige el evento #2: era otro día" },
  { id: 2, paso_id: 1, nota: null },
  { id: 1, paso_id: 9, nota: "Hablar del evento #3" },
];

test("el último evento de cada paso es el más reciente", () => {
  const ultimos = ultimosPorPaso(EVENTOS);
  assert.equal(ultimos[1].id, 3);
  assert.equal(ultimos[9].id, 1);
});

test("solo cuenta como corregido el que dice la API, no cualquier nota", () => {
  assert.deepEqual([...idsCorregidos(EVENTOS)], [2]);
});

test("se propone empezar un paso y, si ya está en curso, terminarlo", () => {
  assert.equal(siguienteEstado("pendiente"), "en_curso");
  assert.equal(siguienteEstado("en_curso"), "hecho");
});

test("volver a pendiente quita la fecha", () => {
  const datos = { estado: "pendiente", fecha_real: "2026-12-01", fecha_aproximada: true, nota: "x" };
  assert.deepEqual(limpiarFecha(datos), {
    estado: "pendiente",
    fecha_real: null,
    fecha_aproximada: false,
    nota: "x",
  });
});

test("sin fecha no hay fecha aproximada; con ella se respeta", () => {
  const base = { estado: "hecho", fecha_aproximada: true };
  assert.equal(limpiarFecha({ ...base, fecha_real: null }).fecha_aproximada, false);
  assert.equal(limpiarFecha({ ...base, fecha_real: "2026-12-01" }).fecha_aproximada, true);
});

test("un paso ya hecho no sale como bloqueado", () => {
  assert.equal(estaBloqueado({ bloqueado: true, estado: "pendiente" }), true);
  assert.equal(estaBloqueado({ bloqueado: true, estado: "hecho" }), false);
  assert.equal(estaBloqueado({ bloqueado: false, estado: "pendiente" }), false);
});

test("lo que no aplica cuenta como completado", () => {
  const pasos = ["hecho", "no_aplica", "en_curso", "pendiente"].map((estado) => ({ estado }));
  assert.equal(contarHechos(pasos), 2);
});

test("las fechas se enseñan como día/mes/año", () => {
  assert.equal(fecha("2026-12-30"), "30/12/2026");
  assert.equal(fecha(null), "—");
  assert.match(hoy(), /^\d{4}-\d{2}-\d{2}$/);
});
