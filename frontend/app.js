// Panel del equipo · Profes Nómadas
// Sin dependencias: habla con la API en /api (nginx la redirige al backend).
const API = "/api";

const RITMO = {
  normal: "Normal",
  mas_lento: "Más lento",
  parado: "Parado",
  sin_referencia: "Sin referencia",
};
const ESTADO_PROFE = {
  activa: "Activa",
  pausada: "Pausada",
  finalizada: "Finalizada",
  abandono: "Abandono",
};
const ESTADO_PASO = {
  pendiente: "Pendiente",
  en_curso: "En curso",
  hecho: "Hecho",
  no_aplica: "No aplica",
};

const $ = (id) => document.getElementById(id);
let profes = [];
let programas = [];
let profeAbierta = null;

function esc(texto) {
  return String(texto ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c],
  );
}

function fecha(iso) {
  if (!iso) return "—";
  return new Date(iso).toLocaleDateString("es-ES", { day: "numeric", month: "short", year: "numeric" });
}

async function api(ruta, opciones = {}) {
  const r = await fetch(API + ruta, {
    headers: { "Content-Type": "application/json" },
    ...opciones,
  });
  if (!r.ok) {
    let detalle = `Error ${r.status}`;
    try {
      const cuerpo = await r.json();
      detalle = typeof cuerpo.detail === "string" ? cuerpo.detail : detalle;
    } catch {
      /* respuesta sin JSON */
    }
    throw new Error(detalle);
  }
  return r.json();
}

function avisar(texto) {
  const el = $("aviso");
  el.textContent = texto;
  el.hidden = false;
  clearTimeout(avisar.t);
  avisar.t = setTimeout(() => (el.hidden = true), 2600);
}

// ---------- Listado ----------
async function cargarProfes() {
  profes = await api("/profes");
  pintarResumen();
  pintarTabla();
}

function pintarResumen() {
  const activas = profes.filter((p) => p.estado === "activa");
  const cuenta = (r) => activas.filter((p) => p.ritmo === r).length;
  const tarjetas = [
    ["Profes activas", activas.length, ""],
    ["Paradas", cuenta("parado"), "parado"],
    ["Más lentas de lo normal", cuenta("mas_lento"), "mas_lento"],
    ["A buen ritmo", cuenta("normal"), "normal"],
  ];
  $("resumen").innerHTML = tarjetas
    .map(
      ([etiqueta, valor, ritmo]) => `
      <div class="tarjeta">
        <div class="valor">${valor}</div>
        <div class="etiqueta">${ritmo ? `<span class="chip ${ritmo}">${esc(etiqueta)}</span>` : esc(etiqueta)}</div>
      </div>`,
    )
    .join("");
}

function filtradas() {
  const programa = $("f-programa").value;
  const estado = $("f-estado").value;
  const ritmo = $("f-ritmo").value;
  const buscar = $("f-buscar").value.trim().toLowerCase();
  return profes.filter(
    (p) =>
      (!programa || p.programa_id === Number(programa)) &&
      (!estado || p.estado === estado) &&
      (!ritmo || p.ritmo === ritmo) &&
      (!buscar || p.codigo.toLowerCase().includes(buscar)),
  );
}

function pintarTabla() {
  const filas = filtradas();
  $("vacio").hidden = filas.length > 0;
  $("tabla").innerHTML = filas
    .map((p) => {
      const pct = p.pasos_total ? Math.round((100 * p.pasos_hechos) / p.pasos_total) : 0;
      const ritmo = p.ritmo
        ? `<span class="chip ${p.ritmo}">${RITMO[p.ritmo] ?? esc(p.ritmo)}</span>`
        : `<span class="chip neutro">—</span>`;
      return `
        <tr data-id="${esc(p.id)}" class="${profeAbierta === p.id ? "sel" : ""}">
          <td class="codigo">${esc(p.codigo)}</td>
          <td>${esc(p.programa_nombre)}</td>
          <td>${esc(p.paso ?? "—")}</td>
          <td><span class="barra-prog"><span style="width:${pct}%"></span></span>${p.pasos_hechos}/${p.pasos_total}</td>
          <td class="num">${p.dias_en_paso ?? "—"}</td>
          <td>${ritmo}</td>
          <td>${ESTADO_PROFE[p.estado] ?? esc(p.estado)}</td>
        </tr>`;
    })
    .join("");
}

// ---------- Ficha ----------
async function abrirFicha(id) {
  profeAbierta = id;
  pintarTabla();
  const f = await api(`/profes/${id}`);
  $("ficha-codigo").textContent = f.codigo;
  $("ficha-meta").textContent = `${f.programa_nombre} · alta el ${fecha(f.fecha_alta)}`;
  $("ficha-estado").value = f.estado;

  $("ficha-pasos").innerHTML = f.pasos
    .map((p) => {
      let botones = "";
      if (p.estado === "pendiente") {
        botones = `<button class="btn mini" data-paso="${p.id}" data-estado="en_curso"
          ${p.bloqueado ? 'disabled title="Falta terminar un paso anterior"' : ""}>Empezar</button>`;
      } else if (p.estado === "en_curso") {
        botones = `<button class="btn mini primario" data-paso="${p.id}" data-estado="hecho">Hecho</button>`;
      } else {
        botones = `<button class="btn mini" data-paso="${p.id}" data-estado="en_curso">Reabrir</button>`;
      }
      const detalle = [
        ESTADO_PASO[p.estado],
        p.fecha_real && p.estado === "hecho" ? fecha(p.fecha_real) : null,
        p.bloqueado && p.estado === "pendiente" ? "bloqueado" : null,
        p.depende_de_externo ? `depende de ${p.depende_de_externo}` : null,
      ]
        .filter(Boolean)
        .join(" · ");
      return `
        <li class="${p.estado}">
          <span class="punto">${p.estado === "hecho" ? "✓" : ""}</span>
          <div><div class="nombre">${p.orden}. ${esc(p.nombre)}</div><div class="detalle">${esc(detalle)}</div></div>
          <div class="botones">${botones}</div>
        </li>`;
    })
    .join("");

  $("ficha-eventos").innerHTML = f.eventos.length
    ? f.eventos
        .map(
          (e) => `
        <li>${esc(e.paso)} → <strong>${ESTADO_PASO[e.estado] ?? esc(e.estado)}</strong>
          ${e.nota ? `<div class="cuando">${esc(e.nota)}</div>` : ""}
          <div class="cuando">pasó el ${fecha(e.fecha_real)} · apuntado el ${fecha(e.fecha_registro)} · ${esc(e.origen)}</div>
        </li>`,
        )
        .join("")
    : `<li class="cuando">Sin movimientos todavía.</li>`;

  $("ficha").hidden = false;
}

function cerrarFicha() {
  profeAbierta = null;
  $("ficha").hidden = true;
  pintarTabla();
}

async function registrarPaso(pasoId, estado) {
  try {
    await api(`/profes/${profeAbierta}/eventos`, {
      method: "POST",
      body: JSON.stringify({ paso_id: Number(pasoId), estado }),
    });
    avisar(`Paso marcado como «${ESTADO_PASO[estado].toLowerCase()}»`);
    await Promise.all([cargarProfes(), abrirFicha(profeAbierta)]);
  } catch (err) {
    avisar(err.message);
  }
}

async function cambiarEstado(estado) {
  try {
    await api(`/profes/${profeAbierta}`, { method: "PATCH", body: JSON.stringify({ estado }) });
    avisar(`Estado cambiado a «${ESTADO_PROFE[estado]}»`);
    await cargarProfes();
  } catch (err) {
    avisar(err.message);
  }
}

// ---------- Alta ----------
function abrirAlta() {
  $("form-nueva").reset();
  $("n-fecha").value = new Date().toISOString().slice(0, 10);
  $("n-error").hidden = true;
  $("dlg-nueva").showModal();
}

async function darDeAlta(ev) {
  ev.preventDefault();
  const datos = {
    programa_id: Number($("n-programa").value),
    fecha_alta: $("n-fecha").value || null,
    codigo: $("n-codigo").value.trim() || null,
  };
  try {
    const nueva = await api("/profes", { method: "POST", body: JSON.stringify(datos) });
    $("dlg-nueva").close();
    avisar(`Profe ${nueva.codigo} dada de alta`);
    await cargarProfes();
    await abrirFicha(nueva.id);
  } catch (err) {
    $("n-error").textContent = err.message;
    $("n-error").hidden = false;
  }
}

// ---------- Arranque ----------
async function iniciar() {
  programas = await api("/programas");
  const opciones = programas.map((g) => `<option value="${g.id}">${esc(g.nombre)}</option>`).join("");
  $("f-programa").insertAdjacentHTML("beforeend", opciones);
  $("n-programa").innerHTML = opciones;

  ["f-programa", "f-estado", "f-ritmo"].forEach((id) => $(id).addEventListener("change", pintarTabla));
  $("f-buscar").addEventListener("input", pintarTabla);
  $("tabla").addEventListener("click", (ev) => {
    const fila = ev.target.closest("tr[data-id]");
    if (fila) abrirFicha(fila.dataset.id).catch((err) => avisar(err.message));
  });
  $("ficha-cerrar").addEventListener("click", cerrarFicha);
  $("ficha-estado").addEventListener("change", (ev) => cambiarEstado(ev.target.value));
  $("ficha-pasos").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-paso]");
    if (b && !b.disabled) registrarPaso(b.dataset.paso, b.dataset.estado);
  });
  $("btn-nueva").addEventListener("click", abrirAlta);
  $("n-cancelar").addEventListener("click", () => $("dlg-nueva").close());
  $("form-nueva").addEventListener("submit", darDeAlta);
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && !$("ficha").hidden && !$("dlg-nueva").open) cerrarFicha();
  });

  await cargarProfes();
}

iniciar().catch((err) => {
  $("tabla").innerHTML = "";
  $("vacio").hidden = false;
  $("vacio").textContent = `No se puede conectar con la API: ${err.message}`;
});
