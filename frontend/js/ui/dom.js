// Crear elementos HTML sin innerHTML.
//
//   el("button", { class: "btn primario", onclick: guardar }, "Guardar")
//   el("td", {}, profe.codigo)
//
// Los textos se meten siempre como texto, nunca como HTML: si un dato trae "<script>",
// se ve tal cual y no se ejecuta. Por eso las secciones pintan datos con el() y no
// con innerHTML.

export function el(etiqueta, props = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(props)) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (clave === "class") nodo.className = valor;
    else if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2).toLowerCase(), valor);
    else if (clave in nodo && typeof valor !== "string") nodo[clave] = valor;
    else nodo.setAttribute(clave, valor === true ? "" : valor);
  }
  nodo.append(...hijos.flat().filter((h) => h !== null && h !== undefined && h !== false));
  return nodo;
}
