// Sección Analítica: resumen, alertas, cuellos de botella, referencias y recálculo de ritmos.
//
// API:
//   GET  /analitica/resumen
//   GET  /analitica/alertas
//   GET  /analitica/cuellos-botella
//   GET  /analitica/referencias
//   POST /analitica/recalcular-ritmos

import { api } from "../../js/api.js";
import { avisar, avisarError } from "../../js/ui/avisos.js";
import { el } from "../../js/ui/dom.js";
import { tabla } from "../../js/ui/tabla.js";

export function montar(contenedor) {
  const contenido = el("div", {}, el("p", { class: "sub" }, "Cargando analítica…"));

  const btnRecalcular = el(
    "button",
    { class: "btn primario", onclick: () => recalcular(btnRecalcular, recargar) },
    "Recalcular ritmos",
  );

  contenedor.append(
    el(
      "div",
      { class: "cabecera" },
      el(
        "div",
        {},
        el("h1", {}, "Analítica"),
        el("p", { class: "sub" }, "Resumen del estado de las profes, alertas, cuellos de botella y duraciones de referencia."),
      ),
      btnRecalcular,
    ),
    contenido,
  );

  async function recargar() {
    contenido.replaceChildren(el("p", { class: "sub" }, "Cargando analítica…"));
    try {
      const [resumen, alertas, cuellos, referencias] = await Promise.all([
        api.get("/analitica/resumen"),
        api.get("/analitica/alertas"),
        api.get("/analitica/cuellos-botella"),
        api.get("/analitica/referencias"),
      ]);

      contenido.replaceChildren(
        bloqueResumen(resumen),
        bloqueTabla("Alertas (profes lentas o paradas)", alertas, "No hay alertas ahora mismo."),
        bloqueTabla("Cuellos de botella por paso", cuellos, "No hay datos de cuellos de botella."),
        bloqueTabla("Duraciones de referencia por paso", referencias, "No hay duraciones de referencia calculadas."),
      );
    } catch (error) {
      contenido.replaceChildren(
        el("p", { class: "error-form" }, error.message),
        el("button", { class: "btn", onclick: recargar }, "Reintentar"),
      );
    }
  }

  recargar();
}

async function recalcular(boton, recargar) {
  boton.disabled = true;
  try {
    await api.post("/analitica/recalcular-ritmos");
    avisar("Ritmos recalculados correctamente");
    await recargar();
  } catch (error) {
    avisarError(error);
  } finally {
    boton.disabled = false;
  }
}

function bloqueResumen(resumen) {
  if (!resumen || typeof resumen !== "object") {
    return el("section", {}, el("h2", {}, "Resumen"), el("p", { class: "sub" }, "Sin datos de resumen."));
  }
  const tarjetas = Object.entries(resumen).map(([clave, valor]) =>
    el(
      "div",
      { class: "tarjeta", style: "padding: 1rem; border: 1px solid #ddd; border-radius: 8px; min-width: 150px;" },
      el("div", { class: "sub" }, clave.replaceAll("_", " ")),
      el("div", { style: "font-size: 1.5rem; font-weight: bold;" }, valor === null || valor === undefined ? "—" : String(valor)),
    ),
  );
  return el(
    "section",
    { style: "margin-bottom: 1.5rem;" },
    el("h2", {}, "Resumen"),
    el("div", { style: "display: flex; gap: 1rem; flex-wrap: wrap;" }, ...tarjetas),
  );
}

function bloqueTabla(titulo, datos, textoVacio) {
  const filas = Array.isArray(datos) ? datos : [];
  const columnas = filas.length
    ? Object.keys(filas[0]).map((clave) => ({
        titulo: clave.replaceAll("_", " "),
        valor: (f) => (f[clave] === null || f[clave] === undefined ? "—" : String(f[clave])),
        ordenar: (f) => f[clave],
      }))
    : [];

  return el(
    "section",
    { style: "margin-bottom: 1.5rem;" },
    el("h2", {}, titulo),
    tabla({ filas, vacio: textoVacio, columnas }),
  );
}