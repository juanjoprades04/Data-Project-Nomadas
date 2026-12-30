// Tests de las reglas de los ficheros que se suben (secciones/profes/ficheros.js).

import assert from "node:assert/strict";
import { test } from "node:test";

import {
  problemaDelFichero,
  tamano,
  TAMANO_MAXIMO,
  tipoMime,
} from "../secciones/profes/ficheros.js";

test("el tipo sale de la última extensión, en mayúsculas o minúsculas", () => {
  assert.equal(tipoMime("Mi CV.PDF"), "application/pdf");
  assert.equal(tipoMime("foto.jpeg"), "image/jpeg");
  assert.equal(tipoMime("cv.pdf.exe"), null);
  assert.equal(tipoMime("sin_extension"), null);
});

test("se avisa del formato, del fichero vacío y del tamaño antes de subirlo", () => {
  assert.match(problemaDelFichero({ name: "notas.xlsx", size: 10 }), /Formato no admitido/);
  assert.match(problemaDelFichero({ name: "cv.pdf", size: 0 }), /vacío/);
  assert.match(problemaDelFichero({ name: "cv.pdf", size: TAMANO_MAXIMO + 1 }), /10 MB/);
  assert.equal(problemaDelFichero({ name: "cv.pdf", size: TAMANO_MAXIMO }), "");
});

test("el tamaño se lee en su unidad", () => {
  assert.equal(tamano(512), "512 B");
  assert.equal(tamano(2048), "2 KB");
  assert.equal(tamano(2411724), "2,3 MB");
});
