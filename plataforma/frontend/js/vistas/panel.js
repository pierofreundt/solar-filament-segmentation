// Panel: actividad de la plataforma y estado del modelo. Todo sale de la base de
// datos de análisis; si no hay análisis, se muestran estados vacíos (nunca datos inventados).

import { api } from "../api.js";
import { barrasHorizontales, graficoTemporal } from "../graficos.js";
import { bloqueError, etiquetaNivel, NOMBRE_FUENTE, NOMBRE_METODO, vacio } from "../ui.js";
import { entero, esc, fechaObs, num, porcentaje } from "../util.js";

const LIMBO = `<svg class="limbo" viewBox="0 0 420 200" aria-hidden="true">
  <path d="M40 200 A260 260 0 0 1 420 -10"/><path d="M80 200 A230 230 0 0 1 420 20"/>
  <path d="M120 200 A200 200 0 0 1 420 50"/><path d="M160 200 A170 170 0 0 1 420 80"/></svg>`;

export async function vistaPanel(main) {
  main.innerHTML = `<div class="pagina"><div class="encabezado">${LIMBO}<div><h1>Panel</h1>
    <p>Actividad de análisis y desempeño del modelo de detección de filamentos.</p></div>
    <div class="encabezado-acciones"><a class="boton boton-primario" href="#/analizar">Nuevo análisis</a></div></div>
    <div class="rejilla rejilla-4">${'<div class="tarjeta indicador"><div class="esqueleto" style="height:54px"></div></div>'.repeat(4)}</div></div>`;

  let r;
  try {
    r = await api.resumen();
  } catch (e) {
    main.querySelector(".rejilla").outerHTML = bloqueError(e.message);
    return;
  }

  const mp = r.metricas_prueba && r.metricas_prueba.unet;
  const tarjetaModelo = mp ? `
      <div class="cifras">
        <div class="cifra"><div class="etiqueta">PQ</div><div class="valor">${num(mp.pq, 3)}</div><div class="nota">métrica de la competencia</div></div>
        <div class="cifra"><div class="etiqueta">F1 de filamentos</div><div class="valor">${num(mp.f1, 3)}</div><div class="nota">IoU mínima 0,5</div></div>
        <div class="cifra"><div class="etiqueta">Dice de píxeles</div><div class="valor">${num(mp.dice, 3)}</div><div class="nota">media por imagen</div></div>
      </div>
      <p class="ayuda separado">Medido una sola vez en ${r.metricas_prueba.n_imagenes} imágenes de prueba con anotación, que el
      modelo no vio al entrenar. Estas cifras no cambian con el uso de la plataforma.</p>
      <a class="sub" href="#/modelo">Ver la evaluación completa</a>`
    : `<p class="sub">Las métricas de prueba aparecerán cuando se ejecute el notebook de evaluación.</p>`;

  main.innerHTML = `<div class="pagina">
    <div class="encabezado">${LIMBO}<div><h1>Panel</h1>
      <p>Actividad de análisis y desempeño del modelo de detección de filamentos.</p></div>
      <div class="encabezado-acciones"><a class="boton boton-primario" href="#/analizar">Nuevo análisis</a></div></div>

    <div class="rejilla rejilla-4">
      <div class="tarjeta indicador"><div class="etiqueta">Análisis realizados</div><div class="valor">${entero(r.total_analisis)}</div>
        <div class="nota">${r.analisis_con_referencia} con anotación de referencia</div></div>
      <div class="tarjeta indicador"><div class="etiqueta">Filamentos detectados</div><div class="valor">${entero(r.total_filamentos)}</div>
        <div class="nota">suma de todos los análisis</div></div>
      <div class="tarjeta indicador"><div class="etiqueta">Alertas pendientes</div><div class="valor">${entero(r.alertas_pendientes)}</div>
        <div class="nota"><a href="#/alertas">revisar</a></div></div>
      <div class="tarjeta indicador"><div class="etiqueta">Última observación analizada</div>
        <div class="valor" style="font-size:18px;margin-top:10px">${r.ultima_observacion ? esc(fechaObs(r.ultima_observacion)) : "Ninguna"}</div></div>
    </div>

    <div class="rejilla rejilla-1-2 separado">
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Estado del modelo</h2>
          ${r.modelo_cargado ? '<span class="etiqueta-estado bueno">Cargado</span>' : '<span class="etiqueta-estado prioritaria">No disponible</span>'}</div>
        ${tarjetaModelo}
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Área filamentaria por observación</h2><span class="sub">U-Net, % del disco solar</span></div>
        <div data-serie></div>
      </section>
    </div>

    <div class="rejilla rejilla-3 separado">
      <section class="tarjeta"><div class="tarjeta-cabecera"><h2>Análisis por fuente</h2></div><div data-fuentes></div></section>
      <section class="tarjeta"><div class="tarjeta-cabecera"><h2>Alertas recientes</h2><a class="sub" href="#/alertas">Todas</a></div><div data-alertas></div></section>
      <section class="tarjeta"><div class="tarjeta-cabecera"><h2>Últimos análisis</h2><a class="sub" href="#/historial">Historial</a></div><div data-ultimos></div></section>
    </div></div>`;

  const q = (s) => main.querySelector(s);

  if (r.serie.length) {
    // Solo los últimos 30 días con observaciones: unir con una línea imágenes de 2011 y de 2026 no dice nada
    const fecha = (s) => new Date(s.fecha_obs.replace(" ", "T") + "Z");
    let ultima = 0;
    for (const s of r.serie) ultima = Math.max(ultima, fecha(s).getTime());
    const recientes = r.serie.filter((s) => fecha(s).getTime() >= ultima - 30 * 86400000);
    const omitidos = r.serie.length - recientes.length;
    const puntos = recientes.map((s) => ({
      x: fecha(s),
      y: s.area_pct_disco,
      info: `<b>${esc(fechaObs(s.fecha_obs))}</b><br><span>${esc(s.sitio || "")}</span><br>${porcentaje(s.area_pct_disco)} del disco, ${s.n_filamentos} filamentos`,
      textoAccesible: `${fechaObs(s.fecha_obs)}: ${porcentaje(s.area_pct_disco)}`,
      alHacerClic: () => { location.hash = `#/analisis/${s.id}`; },
    }));
    let primera = ultima;
    for (const p of puntos) primera = Math.min(primera, p.x.getTime());
    const unDia = ultima - primera <= 86400000;
    const formato = (d) => (unDia ? d.toISOString().slice(11, 16) : d.toISOString().slice(5, 10));
    graficoTemporal(q("[data-serie]"), puntos, { unidad: " %", formatoX: formato });
    q("[data-serie]").insertAdjacentHTML("beforeend",
      `<p class="ayuda separado">Últimos 30 días con observaciones analizadas${unDia ? " (hora UTC)" : ""}. Cada punto es un análisis; clic para abrirlo.
      ${omitidos === 1 ? 'El análisis anterior está en el <a href="#/historial">Historial</a>.' : ""}
      ${omitidos > 1 ? `Los ${omitidos} análisis anteriores están en el <a href="#/historial">Historial</a>.` : ""}</p>`);
  } else {
    q("[data-serie]").innerHTML = vacio("Todavía no hay observaciones analizadas",
      "Analiza imágenes de GONG o del conjunto con anotación para ver cómo cambia el área filamentaria en el tiempo.",
      '<a class="boton boton-chico" href="#/analizar">Ir a Analizar</a>');
  }

  if (r.por_fuente.length) {
    barrasHorizontales(q("[data-fuentes]"), r.por_fuente.map((f) => ({ etiqueta: NOMBRE_FUENTE[f.fuente] || f.fuente, valor: f.cantidad })));
  } else {
    q("[data-fuentes]").innerHTML = vacio("Sin análisis", "Aquí verás cuántos análisis se hicieron con cada fuente de imágenes.");
  }

  q("[data-alertas]").innerHTML = r.alertas_recientes.length
    ? `<div class="lista-compacta">${r.alertas_recientes.map((a) => `
        <a href="#/analisis/${a.analisis_id}"><div><div class="principal-linea">${esc(a.titulo)}</div>
        <div class="secundaria">${esc(fechaObs(a.fecha_obs))}</div></div><div class="derecha">${etiquetaNivel(a.nivel)}</div></a>`).join("")}</div>`
    : vacio("Sin alertas", "Las reglas activas no se cumplieron en ningún análisis.");

  q("[data-ultimos]").innerHTML = r.ultimos.length
    ? `<div class="lista-compacta">${r.ultimos.map((a) => `
        <a href="#/analisis/${a.id}"><img class="miniatura-tabla" src="${api.archivo(a.id, "miniatura.jpg")}" alt="" loading="lazy">
        <div><div class="principal-linea">#${a.id} ${esc(NOMBRE_METODO[a.metodo])}</div>
        <div class="secundaria">${esc(NOMBRE_FUENTE[a.fuente])}</div></div>
        <div class="derecha"><div>${a.n_filamentos}</div><div class="secundaria">filamentos</div></div></a>`).join("")}</div>`
    : vacio("Sin análisis", "Los análisis que hagas aparecerán aquí.");
}
