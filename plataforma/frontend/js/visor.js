// Visor de imágenes del análisis. Recibe la imagen original, la probabilidad de la
// red (PNG de 8 bits) y, si existe, la máscara de referencia. El umbral se aplica
// en el navegador, de modo que el deslizador responde sin volver a llamar a la API.

import { clasePixel, contarSobreUmbral, esc, num } from "./util.js";

const LADO = 1024;
const NARANJA = [244, 114, 48];
const AZUL = [37, 125, 224];
const AGUAMARINA = [0, 184, 148];

// Rampa secuencial de un solo tono (azul), de claro (probabilidad 0) a oscuro (1)
const RAMPA = [[244, 248, 254], [204, 227, 253], [132, 185, 243], [37, 125, 224], [27, 100, 190], [14, 61, 126], [11, 31, 58]];
const TABLA_PROB = (() => {
  const tabla = new Uint8ClampedArray(256 * 3);
  for (let v = 0; v < 256; v += 1) {
    const pos = (v / 255) * (RAMPA.length - 1);
    const i = Math.min(Math.floor(pos), RAMPA.length - 2);
    const f = pos - i;
    for (let c = 0; c < 3; c += 1) tabla[v * 3 + c] = RAMPA[i][c] + (RAMPA[i + 1][c] - RAMPA[i][c]) * f;
  }
  return tabla;
})();

const MODOS = [
  { id: "superposicion", nombre: "Superposición" },
  { id: "original", nombre: "Original" },
  { id: "probabilidad", nombre: "Probabilidad" },
  { id: "mascara", nombre: "Máscara" },
  { id: "errores", nombre: "Errores", soloReferencia: true },
  { id: "comparar", nombre: "Comparar" },
];

async function cargarImagen(url) {
  const img = new Image();
  img.src = url;
  await img.decode();
  return img;
}

function pixeles(img) {
  const c = document.createElement("canvas");
  c.width = LADO;
  c.height = LADO;
  const ctx = c.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(img, 0, 0, LADO, LADO);
  return ctx.getImageData(0, 0, LADO, LADO).data;
}

export function crearVisor(contenedor) {
  contenedor.innerHTML = `
    <div class="visor-barra">
      <div class="visor-titulo" data-titulo>Sin imagen</div>
      <div class="segmentado" role="group" aria-label="Modo de visualización" data-modos></div>
    </div>
    <div class="visor" data-marco>
      <canvas width="${LADO}" height="${LADO}" aria-label="Imagen analizada" hidden></canvas>
      <div class="visor-vacio" data-vacio>
        <svg viewBox="0 0 56 56" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="28" cy="28" r="20"/><path d="M17 31c5-1 7-6 14-5.6 2.6.1 4.6 1 6.4 2.2" stroke-linecap="round"/></svg>
        <p>Elige una imagen de la lista o carga una propia para empezar.</p>
      </div>
    </div>
    <div class="visor-pie">
      <div class="leyenda" data-leyenda></div>
      <label class="umbral" data-bloque-umbral hidden>
        <span>Umbral</span>
        <input type="range" min="0.05" max="0.95" step="0.01" value="0.5" data-umbral aria-label="Umbral de visualización">
        <output data-umbral-valor>0,50</output>
      </label>
      <span class="ayuda" data-area></span>
    </div>`;

  const q = (sel) => contenedor.querySelector(sel);
  const canvas = q("canvas");
  const ctx = canvas.getContext("2d");
  const marco = q("[data-marco]");
  const estado = {
    modo: "superposicion", umbral: 0.5, original: null, prob: null, ref: null, imgOriginal: null,
    esProbabilidad: true, areaDisco1024: null, divisor: 0.5, cargado: false, umbralOperacion: 0.5,
  };
  let marcoDivisor = null;
  let capaProceso = null;

  function pintarModos() {
    const cont = q("[data-modos]");
    cont.innerHTML = "";
    for (const m of MODOS) {
      if (m.soloReferencia && !estado.ref) continue;
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = m.nombre;
      b.setAttribute("aria-pressed", String(estado.modo === m.id));
      b.disabled = !estado.cargado || (m.id === "probabilidad" && !estado.esProbabilidad);
      b.addEventListener("click", () => cambiarModo(m.id));
      cont.appendChild(b);
    }
  }

  function leyenda() {
    const l = q("[data-leyenda]");
    const items = {
      superposicion: '<span><i style="background:rgb(244,114,48)"></i>Filamentos detectados</span>',
      original: '<span>Imagen H-alfa sin procesar</span>',
      probabilidad: '<span>Probabilidad 0<span class="escala"></span>1</span>',
      mascara: '<span><i style="background:#fff;border:1px solid #c5ccd8"></i>Filamento</span><span><i style="background:#0b1f3a"></i>Fondo</span>',
      errores: '<span><i style="background:rgb(0,184,148)"></i>Acierto</span><span><i style="background:rgb(244,114,48)"></i>Falso positivo</span><span><i style="background:rgb(37,125,224)"></i>Omisión</span>',
      comparar: '<span>Izquierda: original. Derecha: detección. Arrastra el divisor.</span>',
    };
    l.innerHTML = items[estado.modo] || "";
  }

  function dibujar() {
    if (!estado.cargado) return;
    const salida = ctx.createImageData(LADO, LADO);
    const d = salida.data;
    const o = estado.original;
    const p = estado.prob;
    const r = estado.ref;
    const limite = Math.round(estado.umbral * 255);
    const corte = Math.round(estado.divisor * LADO);
    for (let i = 0, k = 0; i < d.length; i += 4, k += 1) {
      const pred = p[i] >= limite;
      let modo = estado.modo;
      if (modo === "comparar") modo = (k % LADO) < corte ? "original" : "superposicion";
      if (modo === "original") {
        d[i] = o[i]; d[i + 1] = o[i + 1]; d[i + 2] = o[i + 2];
      } else if (modo === "superposicion") {
        if (pred) {
          d[i] = o[i] * 0.35 + NARANJA[0] * 0.65; d[i + 1] = o[i + 1] * 0.35 + NARANJA[1] * 0.65; d[i + 2] = o[i + 2] * 0.35 + NARANJA[2] * 0.65;
        } else {
          d[i] = o[i]; d[i + 1] = o[i + 1]; d[i + 2] = o[i + 2];
        }
      } else if (modo === "probabilidad") {
        const v = p[i] * 3;
        d[i] = TABLA_PROB[v]; d[i + 1] = TABLA_PROB[v + 1]; d[i + 2] = TABLA_PROB[v + 2];
      } else if (modo === "mascara") {
        const v = pred ? 255 : 0;
        d[i] = pred ? v : 11; d[i + 1] = pred ? v : 31; d[i + 2] = pred ? v : 58;
      } else if (modo === "errores") {
        const clase = clasePixel(pred, r && r[i] > 127);
        const base = o[i] * 0.5;
        let color = null;
        if (clase === 1) color = AGUAMARINA;
        else if (clase === 2) color = NARANJA;
        else if (clase === 3) color = AZUL;
        if (color) { d[i] = color[0]; d[i + 1] = color[1]; d[i + 2] = color[2]; }
        else { d[i] = base; d[i + 1] = base; d[i + 2] = base; }
      }
      d[i + 3] = 255;
    }
    ctx.putImageData(salida, 0, 0);
    actualizarArea();
  }

  function actualizarArea() {
    const area = q("[data-area]");
    if (!estado.cargado || !estado.esProbabilidad) { area.textContent = ""; return; }
    const sobre = contarSobreUmbral(estado.prob, estado.umbral, 4);
    if (estado.areaDisco1024) {
      area.textContent = `Sobre el umbral: ${num((100 * sobre) / estado.areaDisco1024, 2)} % del disco`;
    } else {
      area.textContent = `Sobre el umbral: ${num((100 * sobre) / (LADO * LADO), 2)} % de la imagen`;
    }
  }

  function cambiarModo(modo) {
    estado.modo = modo;
    pintarModos();
    leyenda();
    if (modo === "comparar") ponerDivisor(); else quitarDivisor();
    dibujar();
  }

  function ponerDivisor() {
    if (marcoDivisor) return;
    marcoDivisor = document.createElement("div");
    marcoDivisor.className = "divisor";
    marcoDivisor.setAttribute("role", "slider");
    marcoDivisor.setAttribute("aria-label", "Posición del divisor");
    marcoDivisor.tabIndex = 0;
    marco.appendChild(marcoDivisor);
    const ubicar = () => {
      const caja = canvas.getBoundingClientRect();
      const marcoCaja = marco.getBoundingClientRect();
      marcoDivisor.style.left = `${caja.left - marcoCaja.left + caja.width * estado.divisor - 1}px`;
    };
    ubicar();
    const mover = (ev) => {
      const caja = canvas.getBoundingClientRect();
      const x = (ev.touches ? ev.touches[0].clientX : ev.clientX) - caja.left;
      estado.divisor = Math.min(0.98, Math.max(0.02, x / caja.width));
      ubicar();
      requestAnimationFrame(dibujar);
    };
    const soltar = () => {
      window.removeEventListener("pointermove", mover);
      window.removeEventListener("pointerup", soltar);
    };
    marco.addEventListener("pointerdown", (ev) => {
      if (estado.modo !== "comparar") return;
      mover(ev);
      window.addEventListener("pointermove", mover);
      window.addEventListener("pointerup", soltar);
    });
    marcoDivisor.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowLeft") estado.divisor = Math.max(0.02, estado.divisor - 0.05);
      if (ev.key === "ArrowRight") estado.divisor = Math.min(0.98, estado.divisor + 0.05);
      ubicar();
      dibujar();
    });
    window.addEventListener("resize", ubicar);
  }

  function quitarDivisor() {
    if (marcoDivisor) { marcoDivisor.remove(); marcoDivisor = null; }
  }

  const deslizador = q("[data-umbral]");
  deslizador.addEventListener("input", () => {
    estado.umbral = Number(deslizador.value);
    q("[data-umbral-valor]").textContent = num(estado.umbral, 2);
    requestAnimationFrame(dibujar);
  });

  pintarModos();

  return {
    async mostrarOriginal(url, titulo) {
      quitarDivisor();
      estado.cargado = false;
      estado.ref = null;
      const img = await cargarImagen(url);
      canvas.hidden = false;
      q("[data-vacio]").hidden = true;
      ctx.drawImage(img, 0, 0, LADO, LADO);
      q("[data-titulo]").innerHTML = titulo;
      q("[data-bloque-umbral]").hidden = true;
      q("[data-leyenda]").innerHTML = '<span>Vista previa. Pulsa "Analizar imagen" para ejecutar el modelo.</span>';
      q("[data-area]").textContent = "";
      pintarModos();
    },

    async mostrarResultado({ original, probabilidad, referencia, umbral, esProbabilidad, titulo, areaDisco }) {
      const [imgO, imgP, imgR] = await Promise.all([
        cargarImagen(original), cargarImagen(probabilidad), referencia ? cargarImagen(referencia) : Promise.resolve(null),
      ]);
      estado.original = pixeles(imgO);
      estado.prob = pixeles(imgP);
      estado.ref = imgR ? pixeles(imgR) : null;
      estado.esProbabilidad = esProbabilidad;
      estado.umbral = esProbabilidad ? umbral : 0.5;
      estado.umbralOperacion = estado.umbral;
      estado.areaDisco1024 = areaDisco ? areaDisco / 4 : null;
      estado.cargado = true;
      if (estado.modo === "errores" && !estado.ref) estado.modo = "superposicion";
      if (estado.modo === "probabilidad" && !esProbabilidad) estado.modo = "superposicion";
      canvas.hidden = false;
      q("[data-vacio]").hidden = true;
      q("[data-titulo]").innerHTML = titulo;
      deslizador.value = String(estado.umbral);
      q("[data-umbral-valor]").textContent = num(estado.umbral, 2);
      q("[data-bloque-umbral]").hidden = !esProbabilidad;
      cambiarModo(estado.modo);
    },

    procesando(activo, texto = "Ejecutando la U-Net", detalle = "En CPU tarda unos segundos") {
      if (activo) {
        if (!capaProceso) {
          capaProceso = document.createElement("div");
          capaProceso.className = "procesando";
          marco.appendChild(capaProceso);
        }
        capaProceso.innerHTML = `<strong>${esc(texto)}</strong><span>${esc(detalle)}</span>`;
      } else if (capaProceso) {
        capaProceso.remove();
        capaProceso = null;
      }
    },

    vaciar(mensaje) {
      estado.cargado = false;
      quitarDivisor();
      canvas.hidden = true;
      const vacio = q("[data-vacio]");
      vacio.hidden = false;
      if (mensaje) vacio.querySelector("p").textContent = mensaje;
      q("[data-titulo]").textContent = "Sin imagen";
      q("[data-leyenda]").innerHTML = "";
      q("[data-area]").textContent = "";
      q("[data-bloque-umbral]").hidden = true;
      pintarModos();
    },
  };
}
