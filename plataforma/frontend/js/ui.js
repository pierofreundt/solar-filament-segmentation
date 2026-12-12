// Piezas de interfaz compartidas por todas las vistas.

import { api } from "./api.js";
import { entero, esc, fechaLocal, fechaObs, num, porcentaje } from "./util.js";

export const ICONOS = {
  atencion: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M8 2.5l6 11H2z"/><path d="M8 6.5v3M8 11.6v.1"/></svg>',
  prioritaria: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="8" cy="8" r="6"/><path d="M8 4.8v3.6M8 11v.1"/></svg>',
  informativa: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="8" cy="8" r="6"/><path d="M8 7.2v4M8 5v.1"/></svg>',
  bueno: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 8.5l3 3 6-7"/></svg>',
  vacio: '<svg viewBox="0 0 44 44" fill="none" stroke="currentColor" stroke-width="1.4"><circle cx="22" cy="22" r="15"/><path d="M13.5 24.5c4-1 5.5-4.6 11-4.3 2 .1 3.6.8 5 1.7" stroke-linecap="round"/></svg>',
  descargar: '<svg viewBox="0 0 16 16"><path d="M8 2.5v8M4.5 7.5L8 11l3.5-3.5M3 13.5h10"/></svg>',
  documento: '<svg viewBox="0 0 16 16"><path d="M4 2.5h5l3 3v8H4z"/><path d="M9 2.5v3h3"/></svg>',
  basura: '<svg viewBox="0 0 16 16"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M5 4.5l.6 9h4.8l.6-9"/></svg>',
  correo: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3.5" width="12" height="9" rx="1.5"/><path d="M2.5 4.5L8 9l5.5-4.5"/></svg>',
  mensaje: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 3.5h11v7h-6l-3 2.5v-2.5h-2z"/></svg>',
  imagen: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="8" r="5.5"/><path d="M5 9c1.5-.4 2.4-2 5-1.7"/></svg>',
  ficha: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="2.5" width="10" height="11" rx="1.5"/><path d="M5.5 6h5M5.5 8.5h5M5.5 11h3"/></svg>',
  volver: '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3.5L5.5 8l4.5 4.5"/></svg>',
};

export const NOMBRE_NIVEL = { atencion: "Atención", prioritaria: "Prioritaria", informativa: "Informativa" };
export const NOMBRE_FUENTE = {
  referencia: "Prueba con anotación",
  demostracion: "Demostración",
  gong: "GONG en línea",
  subida: "Imagen cargada",
};
export const NOMBRE_METODO = { unet: "U-Net", clasico: "Clásico (etapa 1)" };

export function aviso(texto, tipo = "info") {
  const caja = document.getElementById("avisos");
  const el = document.createElement("div");
  el.className = `aviso ${tipo === "error" ? "error" : ""}`;
  el.setAttribute("role", tipo === "error" ? "alert" : "status");
  el.textContent = texto;
  caja.appendChild(el);
  setTimeout(() => el.remove(), tipo === "error" ? 6500 : 3500);
}

export function confirmar(titulo, texto, textoBoton = "Eliminar") {
  const dialogo = document.getElementById("dialogo");
  document.getElementById("dialogo-titulo").textContent = titulo;
  document.getElementById("dialogo-texto").textContent = texto;
  document.getElementById("dialogo-confirmar").textContent = textoBoton;
  dialogo.showModal();
  return new Promise((resolver) => {
    dialogo.addEventListener("close", () => resolver(dialogo.returnValue === "confirmar"), { once: true });
  });
}

export function etiquetaNivel(nivel) {
  return `<span class="etiqueta-estado ${nivel}">${ICONOS[nivel] || ""}${NOMBRE_NIVEL[nivel] || esc(nivel)}</span>`;
}

export function vacio(titulo, texto, accion = "") {
  return `<div class="vacio">${ICONOS.vacio}<h3>${esc(titulo)}</h3><p>${esc(texto)}</p>${accion}</div>`;
}

export function bloqueError(mensaje) {
  return `<div class="error-bloque" role="alert">${esc(mensaje)}</div>`;
}

export function tituloAnalisis(a) {
  const nombre = a.nombre_original || a.nombre;
  const fecha = a.fecha_obs ? fechaObs(a.fecha_obs) : "sin fecha de observación";
  return `${esc(nombre)}<span>${esc(fecha)}${a.sitio && a.sitio !== "Desconocido" ? `, ${esc(a.sitio)}` : ""}</span>`;
}

export function cifra(etiqueta, valor, nota = "") {
  return `<div class="cifra"><div class="etiqueta">${esc(etiqueta)}</div><div class="valor">${valor}</div>${nota ? `<div class="nota">${esc(nota)}</div>` : ""}</div>`;
}

// Bloque de resultados de un análisis guardado: indicadores, comparación con la
// referencia (solo si existe), alertas, tabla de filamentos y acciones.
export function htmlResultado(a) {
  const ind = a.indicadores;
  const cal = a.calidad;
  const esUnet = a.metodo === "unet";
  const calidadOk = cal.radio_disco_rel >= 0.8 && cal.saturados_pct <= 5;

  const indicadores = `
    <section class="tarjeta">
      <div class="tarjeta-cabecera">
        <h2>Indicadores de esta imagen</h2>
        <span class="sub">${NOMBRE_METODO[a.metodo]}, ${esc(fechaLocal(a.creado))}</span>
      </div>
      <div class="cifras">
        ${cifra("Filamentos detectados", entero(ind.n_filamentos))}
        ${cifra("Área filamentaria", porcentaje(ind.area_pct_disco), "del disco solar")}
        ${cifra("Filamento más largo", ind.largo_max_mm ? `${entero(ind.largo_max_mm)} Mm` : "no disponible", "aproximado")}
        ${cifra("Puntuación media", esUnet ? num(ind.puntuacion_media) : "no aplica", esUnet ? "no calibrada" : "")}
        ${cifra("Calidad de imagen", calidadOk ? "Adecuada" : "Revisar", `radio ${num(cal.radio_disco_rel)}, saturación ${num(cal.saturados_pct, 1)}\u00a0%`)}
        ${cifra("Tiempo de cálculo", `${num(ind.duracion_s, 1)} s`, "en CPU")}
      </div>
      <p class="aviso-metodo separado">Estos valores describen lo que el modelo detectó en esta imagen. No son métricas
      de exactitud: para medir aciertos y errores hace falta una anotación de referencia.</p>
    </section>`;

  let comparacion = "";
  const m = a.metricas_ref;
  if (m) {
    comparacion = `
      <section class="tarjeta">
        <div class="tarjeta-cabecera">
          <h2>Comparación con la anotación de referencia</h2>
          <span class="sub">solo esta imagen</span>
        </div>
        <div class="cifras">
          ${cifra("Dice", num(m.dice, 3), "solapamiento de píxeles")}
          ${cifra("IoU", num(m.iou, 3), "intersección sobre unión")}
          ${cifra("Precision", num(m.precision, 3), `${m.tp} de ${m.tp + m.fp} detecciones correctas`)}
          ${cifra("Recall", num(m.recall, 3), `${m.tp} de ${m.tp + m.fn} filamentos encontrados`)}
          ${cifra("F1", num(m.f1, 3), "media armónica")}
          ${cifra("PQ", num(m.pq, 3), "métrica de la competencia")}
        </div>
        <p class="aviso-metodo separado">Un filamento cuenta como acierto si su IoU con un filamento anotado es al
        menos 0,5 (criterio de emparejamiento de la sesión 11). TP ${m.tp}, FP ${m.fp}, FN ${m.fn}.</p>
      </section>`;
  }

  let alertas = "";
  if (a.alertas && a.alertas.length) {
    alertas = a.alertas.map((al) => `
      <div class="alerta">
        <div class="alerta-icono ${al.nivel}">${ICONOS[al.nivel] || ""}</div>
        <div class="alerta-cuerpo"><h3>${esc(al.titulo)} ${etiquetaNivel(al.nivel)}</h3><p>${esc(al.detalle)}</p>
          <div class="acciones-alerta"><a class="boton boton-chico" href="#/alerta/${al.id}">${ICONOS.ficha}Ver recomendación</a></div></div>
      </div>`).join("");
  } else {
    alertas = `<p class="sub">Ninguna regla activa se cumplió en este análisis.</p>`;
  }

  const filas = (a.filamentos || []).slice(0, 60).map((f) => `
    <tr><td>${f.numero}</td><td class="num">${entero(f.area_px)}</td><td class="num">${entero(f.largo_px)}</td>
    <td class="num">${f.largo_mm === null ? "" : entero(f.largo_mm)}</td>
    <td class="num">${f.puntuacion === null ? "" : num(f.puntuacion)}</td></tr>`).join("");

  return `
    ${indicadores}
    ${comparacion}
    <section class="tarjeta">
      <div class="tarjeta-cabecera"><h2>Alertas</h2><a class="sub" href="#/alertas">Ir a Alertas para avisar al equipo</a></div>
      ${alertas}
    </section>
    <section class="tarjeta">
      <div class="tarjeta-cabecera">
        <h2>Filamentos detectados</h2>
        <div class="encabezado-acciones">
          <a class="boton boton-chico" href="${api.reporte(a.id)}" target="_blank" rel="noopener">${ICONOS.documento}Reporte</a>
          <a class="boton boton-chico" href="${api.archivo(a.id, "mascara.png", true)}">${ICONOS.descargar}Máscara</a>
          <a class="boton boton-chico" href="${api.csvFilamentos(a.id)}">${ICONOS.descargar}CSV</a>
        </div>
      </div>
      ${filas ? `<div class="tabla-envoltura"><table class="tabla">
        <thead><tr><th>N.º</th><th class="num">Área (px)</th><th class="num">Largo (px)</th><th class="num">Largo (Mm)</th><th class="num">Puntuación</th></tr></thead>
        <tbody>${filas}</tbody></table></div>
        <p class="ayuda separado">Medidas sobre la imagen de 2048 px. Ordenados por área. El número coincide con la etiqueta de la superposición en el reporte.</p>`
        : vacio("Sin filamentos", "El modelo no encontró regiones que superen el umbral y el área mínima.")}
    </section>`;
}

export function opcionesVisor(a) {
  return {
    original: api.archivo(a.id, "original.jpg"),
    probabilidad: api.archivo(a.id, "probabilidad.png"),
    referencia: a.metricas_ref ? api.archivo(a.id, "referencia.png") : null,
    umbral: a.parametros && a.parametros.umbral !== undefined ? a.parametros.umbral : 0.5,
    esProbabilidad: a.metodo === "unet",
    titulo: tituloAnalisis(a),
    areaDisco: a.calidad ? a.calidad.area_disco_px : null,
  };
}
