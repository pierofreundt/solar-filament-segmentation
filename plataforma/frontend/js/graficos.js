// Gráficos en SVG, sin librerías externas (la plataforma funciona sin internet).
// Reglas: un solo eje vertical, líneas de 2 px, marcadores de 8 px con anillo del
// color de la superficie, rejilla tenue y un tooltip al pasar el cursor.

import { escalaEje, esc, num } from "./util.js";

const NS = "http://www.w3.org/2000/svg";

function nodo(nombre, atributos = {}, padre = null) {
  const el = document.createElementNS(NS, nombre);
  for (const [k, v] of Object.entries(atributos)) el.setAttribute(k, v);
  if (padre) padre.appendChild(el);
  return el;
}

function crearTooltip(contenedor) {
  const t = document.createElement("div");
  t.className = "tooltip";
  t.setAttribute("role", "status");
  contenedor.appendChild(t);
  return t;
}

function mostrarTooltip(t, x, y, html) {
  t.innerHTML = html;
  t.style.left = `${x}px`;
  t.style.top = `${y}px`;
  t.classList.add("visible");
}

// Serie temporal de puntos unidos por una línea. puntos: [{x: Date, y: número, info: html}]
export function graficoTemporal(contenedor, puntos, { unidad = "", alto = 220, color = "var(--serie-1)", formatoX } = {}) {
  contenedor.innerHTML = "";
  contenedor.classList.add("grafico");
  const ancho = Math.max(contenedor.clientWidth, 320);
  const m = { arriba: 12, derecha: 16, abajo: 26, izquierda: 44 };
  const svg = nodo("svg", { viewBox: `0 0 ${ancho} ${alto}`, role: "img", "aria-label": "Evolución temporal" }, contenedor);
  const xs = puntos.map((p) => p.x.getTime());
  let xMin = Math.min(...xs);
  let xMax = Math.max(...xs);
  if (xMin === xMax) { xMin -= 3600e3; xMax += 3600e3; }
  const { maximo, paso } = escalaEje(Math.max(...puntos.map((p) => p.y)) * 1.1);
  const px = (v) => m.izquierda + ((v - xMin) / (xMax - xMin)) * (ancho - m.izquierda - m.derecha);
  const py = (v) => alto - m.abajo - (v / maximo) * (alto - m.arriba - m.abajo);

  const eje = nodo("g", { class: "eje" }, svg);
  for (let v = 0; v <= maximo + 1e-9; v += paso) {
    nodo("line", { x1: m.izquierda, x2: ancho - m.derecha, y1: py(v), y2: py(v), class: v === 0 ? "eje-base" : "rejilla-linea" }, eje);
    const t = nodo("text", { x: m.izquierda - 8, y: py(v) + 4, "text-anchor": "end" }, eje);
    t.textContent = `${num(v, paso < 1 ? 1 : 0)}${unidad}`;
  }
  const marcas = 4;
  for (let i = 0; i <= marcas; i += 1) {
    const v = xMin + ((xMax - xMin) * i) / marcas;
    const t = nodo("text", { x: px(v), y: alto - 6, "text-anchor": i === 0 ? "start" : i === marcas ? "end" : "middle" }, eje);
    t.textContent = formatoX ? formatoX(new Date(v)) : new Date(v).toISOString().slice(0, 10);
  }

  const ordenados = [...puntos].sort((a, b) => a.x - b.x);
  if (ordenados.length > 1) {
    const d = ordenados.map((p, i) => `${i ? "L" : "M"}${px(p.x.getTime())},${py(p.y)}`).join(" ");
    nodo("path", { d, fill: "none", stroke: color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
  }
  const tooltip = crearTooltip(contenedor);
  for (const p of ordenados) {
    const cx = px(p.x.getTime());
    const cy = py(p.y);
    const g = nodo("g", { tabindex: 0, role: "button", "aria-label": p.textoAccesible || "" }, svg);
    nodo("circle", { cx, cy, r: 6, fill: "var(--superficie)" }, g);
    nodo("circle", { cx, cy, r: 4, fill: color }, g);
    nodo("circle", { cx, cy, r: 12, fill: "transparent", style: "cursor:pointer" }, g);
    const mostrar = () => {
      const caja = svg.getBoundingClientRect();
      const escala = caja.width / ancho;
      mostrarTooltip(tooltip, cx * escala, cy * escala, p.info);
    };
    g.addEventListener("mouseenter", mostrar);
    g.addEventListener("focus", mostrar);
    g.addEventListener("mouseleave", () => tooltip.classList.remove("visible"));
    g.addEventListener("blur", () => tooltip.classList.remove("visible"));
    if (p.alHacerClic) g.addEventListener("click", p.alHacerClic);
  }
}

// Barras horizontales de una sola serie: [{etiqueta, valor}]
export function barrasHorizontales(contenedor, filas, { color = "var(--serie-1)" } = {}) {
  contenedor.innerHTML = "";
  contenedor.classList.add("grafico");
  const ancho = Math.max(contenedor.clientWidth, 280);
  const alturaFila = 34;
  const izquierda = 150;
  const alto = filas.length * alturaFila + 8;
  const svg = nodo("svg", { viewBox: `0 0 ${ancho} ${alto}`, role: "img", "aria-label": "Análisis por fuente" }, contenedor);
  const maximo = Math.max(...filas.map((f) => f.valor), 1);
  const tooltip = crearTooltip(contenedor);
  filas.forEach((f, i) => {
    const y = i * alturaFila + 6;
    const largo = Math.max(2, (f.valor / maximo) * (ancho - izquierda - 48));
    const rot = nodo("text", { x: 0, y: y + 15, class: "rotulo" }, svg);
    rot.textContent = f.etiqueta;
    // Barra de 18 px con el extremo de datos redondeado y la base recta
    const r = 4;
    const d = `M${izquierda},${y + 3} h${largo - r} a${r},${r} 0 0 1 ${r},${r} v${18 - 2 * r} a${r},${r} 0 0 1 ${-r},${r} h${-(largo - r)} z`;
    const barra = nodo("path", { d, fill: color }, svg);
    const val = nodo("text", { x: izquierda + largo + 8, y: y + 16, class: "valor-barra" }, svg);
    val.textContent = String(f.valor);
    const zona = nodo("rect", { x: 0, y, width: ancho, height: alturaFila - 4, fill: "transparent" }, svg);
    zona.addEventListener("mouseenter", () => {
      const caja = svg.getBoundingClientRect();
      const escala = caja.width / ancho;
      mostrarTooltip(tooltip, (izquierda + largo / 2) * escala, (y + 3) * escala, `<b>${esc(f.etiqueta)}</b><br><span>${f.valor} análisis</span>`);
      barra.setAttribute("opacity", "0.85");
    });
    zona.addEventListener("mouseleave", () => { tooltip.classList.remove("visible"); barra.removeAttribute("opacity"); });
  });
}

// Curvas de pérdida de entrenamiento y validación (dos series, mismo eje)
export function curvasPerdida(contenedor, historial, { alto = 240 } = {}) {
  contenedor.innerHTML = "";
  contenedor.classList.add("grafico");
  const leyenda = document.createElement("div");
  leyenda.className = "leyenda-grafico";
  leyenda.innerHTML = '<span><i style="background:var(--serie-1)"></i>Pérdida de entrenamiento</span>' +
    '<span><i style="background:var(--serie-2)"></i>Pérdida de validación</span>';
  contenedor.appendChild(leyenda);
  const ancho = Math.max(contenedor.clientWidth, 320);
  const m = { arriba: 10, derecha: 118, abajo: 28, izquierda: 44 };
  const svg = nodo("svg", { viewBox: `0 0 ${ancho} ${alto}`, role: "img", "aria-label": "Curvas de pérdida" }, contenedor);
  const epocas = historial.map((h) => h.epoca);
  const valores = historial.flatMap((h) => [h.perdida_train, h.perdida_val]);
  const { maximo, paso } = escalaEje(Math.max(...valores) * 1.05);
  const eMin = Math.min(...epocas);
  const eMax = Math.max(...epocas);
  const px = (e) => m.izquierda + ((e - eMin) / Math.max(eMax - eMin, 1)) * (ancho - m.izquierda - m.derecha);
  const py = (v) => alto - m.abajo - (v / maximo) * (alto - m.arriba - m.abajo);
  const eje = nodo("g", { class: "eje" }, svg);
  for (let v = 0; v <= maximo + 1e-9; v += paso) {
    nodo("line", { x1: m.izquierda, x2: ancho - m.derecha, y1: py(v), y2: py(v), class: v === 0 ? "eje-base" : "rejilla-linea" }, eje);
    const t = nodo("text", { x: m.izquierda - 8, y: py(v) + 4, "text-anchor": "end" }, eje);
    t.textContent = num(v, paso < 1 ? 1 : 0);
  }
  for (const e of epocas) {
    if (epocas.length > 12 && e % 2 === 0 && e !== eMax) continue;
    const t = nodo("text", { x: px(e), y: alto - 8, "text-anchor": "middle" }, eje);
    t.textContent = e;
  }
  const tEje = nodo("text", { x: ancho - m.derecha, y: alto - 8, "text-anchor": "start", class: "rotulo", dx: 8 }, svg);
  tEje.textContent = "época";

  const series = [
    { clave: "perdida_train", color: "var(--serie-1)", nombre: "Entrenamiento" },
    { clave: "perdida_val", color: "var(--serie-2)", nombre: "Validación" },
  ];
  for (const s of series) {
    const d = historial.map((h, i) => `${i ? "L" : "M"}${px(h.epoca)},${py(h[s.clave])}`).join(" ");
    nodo("path", { d, fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
    const ultimo = historial[historial.length - 1];
    nodo("circle", { cx: px(ultimo.epoca), cy: py(ultimo[s.clave]), r: 6, fill: "var(--superficie)" }, svg);
    nodo("circle", { cx: px(ultimo.epoca), cy: py(ultimo[s.clave]), r: 4, fill: s.color }, svg);
  }
  // Etiquetas directas al final, separadas si quedan muy cerca
  const ultimo = historial[historial.length - 1];
  let yTrain = py(ultimo.perdida_train);
  let yVal = py(ultimo.perdida_val);
  if (Math.abs(yTrain - yVal) < 14) {
    const centro = (yTrain + yVal) / 2;
    if (yTrain <= yVal) { yTrain = centro - 7; yVal = centro + 7; } else { yTrain = centro + 7; yVal = centro - 7; }
  }
  const et1 = nodo("text", { x: px(ultimo.epoca) + 10, y: yTrain + 4, class: "rotulo" }, svg);
  et1.textContent = `Entrenamiento ${num(ultimo.perdida_train, 3)}`;
  const et2 = nodo("text", { x: px(ultimo.epoca) + 10, y: yVal + 4, class: "rotulo" }, svg);
  et2.textContent = `Validación ${num(ultimo.perdida_val, 3)}`;

  // Guía vertical con tooltip por época
  const tooltip = crearTooltip(contenedor);
  const guia = nodo("line", { y1: m.arriba, y2: alto - m.abajo, stroke: "var(--borde)", "stroke-width": 1, visibility: "hidden" }, svg);
  const zona = nodo("rect", { x: m.izquierda, y: m.arriba, width: ancho - m.izquierda - m.derecha, height: alto - m.arriba - m.abajo, fill: "transparent" }, svg);
  zona.addEventListener("mousemove", (ev) => {
    const caja = svg.getBoundingClientRect();
    const escala = caja.width / ancho;
    const x = (ev.clientX - caja.left) / escala;
    let cercano = historial[0];
    for (const h of historial) if (Math.abs(px(h.epoca) - x) < Math.abs(px(cercano.epoca) - x)) cercano = h;
    guia.setAttribute("x1", px(cercano.epoca));
    guia.setAttribute("x2", px(cercano.epoca));
    guia.setAttribute("visibility", "visible");
    mostrarTooltip(tooltip, px(cercano.epoca) * escala, py(Math.max(cercano.perdida_train, cercano.perdida_val)) * escala,
      `<b>Época ${cercano.epoca}</b><br><span>Entrenamiento</span> ${num(cercano.perdida_train, 3)}<br>` +
      `<span>Validación</span> ${num(cercano.perdida_val, 3)}<br><span>Dice de validación</span> ${num(cercano.dice_val, 3)}`);
  });
  zona.addEventListener("mouseleave", () => { tooltip.classList.remove("visible"); guia.setAttribute("visibility", "hidden"); });
}
