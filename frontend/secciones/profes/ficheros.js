// Reglas de los ficheros que se suben, las mismas que comprueba la API
// (backend/app/routers/documentos_profe.py). Aquí sirven para avisar antes de subirlos.

export const TAMANO_MAXIMO = 10 * 1024 * 1024; // 10 MB

const TIPOS = {
  ".pdf": "application/pdf",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".doc": "application/msword",
  ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
};

export const EXTENSIONES = Object.keys(TIPOS);

// "Mi CV.PDF" -> "application/pdf"; null si el formato no se admite.
export function tipoMime(nombre) {
  const extension = nombre.toLowerCase().match(/\.[a-z0-9]+$/)?.[0];
  return TIPOS[extension] ?? null;
}

// Por qué no se puede subir, o "" si está bien. Recibe un File (o { name, size }).
export function problemaDelFichero({ name, size }) {
  if (!tipoMime(name)) return "Formato no admitido: solo PDF, JPG, PNG o Word (.doc, .docx)";
  if (size === 0) return "El fichero está vacío";
  if (size > TAMANO_MAXIMO) return `El fichero supera los 10 MB (ocupa ${tamano(size)})`;
  return "";
}

// 2411724 -> "2,3 MB"
export function tamano(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  const enKB = bytes / 1024;
  if (enKB < 1024) return `${Math.round(enKB)} KB`;
  return `${(enKB / 1024).toLocaleString("es-ES", { maximumFractionDigits: 1 })} MB`;
}
