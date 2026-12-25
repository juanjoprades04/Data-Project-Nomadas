// Formulario para crear o editar un paso. Lo usan el recorrido y la ficha del paso.

import { api } from "../../js/api.js";
import { formularioEnDialogo } from "../../js/ui/formulario.js";
import { conCodigo, RESPONSABLES } from "./datos.js";

const AYUDA_CODIGO = "Minúsculas, números y _.";

const campos = (alCrear) => [
  {
    nombre: "nombre",
    etiqueta: "Nombre",
    obligatorio: true,
    maxlength: 100,
    ejemplo: "Papeles",
  },
  {
    nombre: "codigo",
    etiqueta: "Código",
    obligatorio: !alCrear,
    maxlength: 50,
    patron: "[a-z0-9_]+",
    ayuda: alCrear ? `${AYUDA_CODIGO} Si lo dejas vacío, sale del nombre.` : AYUDA_CODIGO,
  },
  {
    nombre: "descripcion",
    etiqueta: "Descripción",
    tipo: "area",
    maxlength: 2000,
  },
  {
    nombre: "responsable",
    etiqueta: "Quién lo hace",
    tipo: "seleccion",
    obligatorio: true,
    opciones: RESPONSABLES,
  },
  {
    nombre: "depende_de_externo",
    etiqueta: "Depende de alguien de fuera",
    maxlength: 200,
    ejemplo: "Teaching Council",
    ayuda: "Si hay que esperar a un tercero, a quién. Si no, déjalo vacío.",
  },
];

// Los dos devuelven el paso guardado, o null si se cancela.
export const crearPaso = (programaId) =>
  formularioEnDialogo({
    titulo: "Nuevo paso",
    campos: campos(true),
    enviar: "Añadir al final",
    alEnviar: (datos) => api.post(`/programas/${programaId}/pasos`, conCodigo(datos)),
  });

export const editarPaso = (paso) =>
  formularioEnDialogo({
    titulo: `Editar ${paso.nombre}`,
    campos: campos(false),
    valores: paso,
    alEnviar: (_, cambios) =>
      Object.keys(cambios).length ? api.patch(`/pasos/${paso.id}`, cambios) : paso,
  });
