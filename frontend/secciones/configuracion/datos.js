// Cálculos de las secciones de Configuración, sin nada de pantalla: así se prueban
// en Node (tests/configuracion.test.js).

// Quién hace cada paso. Los valores son los del tipo responsable_paso de la base de datos.
export const RESPONSABLES = [
  { valor: "profe", texto: "La profe" },
  { valor: "equipo", texto: "El equipo" },
  { valor: "profe_y_equipo", texto: "La profe y el equipo" },
  { valor: "externo", texto: "Alguien de fuera" },
];

export const TIPOS_RECURSO = [
  { valor: "video", texto: "Vídeo" },
  { valor: "documento", texto: "Documento" },
  { valor: "enlace", texto: "Enlace" },
];

export const textoDe = (opciones, valor) =>
  opciones.find((o) => o.valor === valor)?.texto ?? valor;

// "Solicitud Teaching Council" -> "solicitud_teaching_council", el formato de la API.
export function codigoDesde(nombre) {
  return nombre
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "") // las tildes, que NFD separa de su letra
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .slice(0, 50)
    .replace(/^_+|_+$/g, "");
}

// Los datos del formulario con el código puesto: el escrito o, si se dejó vacío, el
// que sale del nombre.
export const conCodigo = (datos) => ({
  ...datos,
  codigo: datos.codigo ?? codigoDesde(datos.nombre),
});

// Los ids en el orden nuevo tras subir (-1) o bajar (+1) uno. Si ya está en el
// extremo, el mismo orden.
export function mover(ids, id, salto) {
  const desde = ids.indexOf(id);
  const hasta = desde + salto;
  if (desde < 0 || hasta < 0 || hasta >= ids.length) return ids;
  const nuevo = [...ids];
  [nuevo[desde], nuevo[hasta]] = [nuevo[hasta], nuevo[desde]];
  return nuevo;
}

// Qué se pierde al borrar un paso, para avisar antes. `dependencias` son las del
// programa entero (GET /programas/{id}/dependencias).
export function avisoAlBorrarPaso(paso, dependencias) {
  const requiere = dependencias.filter((d) => d.paso_id === paso.id).map((d) => d.requiere);
  const loRequieren = dependencias.filter((d) => d.requiere_paso_id === paso.id).map((d) => d.paso);
  return [
    requiere.length > 0 && `Dejará de depender de: ${requiere.join(", ")}.`,
    loRequieren.length > 0 && `Dejarán de esperar a este paso: ${loRequieren.join(", ")}.`,
    "Se quita también su lista de documentos, y sus recursos pasan a ser generales.",
    "No se puede deshacer.",
  ]
    .filter(Boolean)
    .join(" ");
}
