// Ficha de decisión de una alerta: qué se detectó, qué conviene hacer, con qué recursos, quién decide en
// cada nivel, qué escenarios hay y con qué datos se sostiene. El contenido lo arma la API
// (GET /api/alertas/{id}/recomendacion, en backend/app/recomendaciones.py) con reglas escritas a mano y los
// números reales del análisis; esta vista solo lo ordena en pantalla.

import { api } from "../api.js";
import { aviso, bloqueError, etiquetaNivel, ICONOS } from "../ui.js";
import { esc } from "../util.js";

const NOMBRE_CONFIANZA = { media: "media", baja: "baja" };

export async function vistaFicha(main, al, alertaId) {
  main.innerHTML = '<div class="pagina"><div class="esqueleto" style="height:320px"></div></div>';
  let f;
  try {
    f = await api.recomendacion(alertaId);
  } catch (e) {
    main.innerHTML = `<div class="pagina">${bloqueError(e.message)}
      <p class="separado"><a href="#/alertas">Volver a Alertas</a></p></div>`;
    return;
  }

  // Cada bloque se arma con un for: una línea de HTML por elemento de la lista que manda la API
  let motivos = "";
  for (const m of f.criticidad.confianza.motivos) motivos += `<li>${esc(m)}</li>`;

  let pasos = "";
  for (const p of f.accion.pasos) pasos += `<li>${esc(p)}</li>`;

  let recursos = "";
  for (const r of f.recursos) {
    // Los recursos públicos (SDO, SOHO, NOAA) llevan enlace; las personas no
    let nombre = esc(r.recurso);
    if (r.enlace) nombre = `<a href="${esc(r.enlace)}" target="_blank" rel="noopener">${nombre}</a>`;
    recursos += `<li><strong>${nombre}</strong><span>${esc(r.uso)}</span></li>`;
  }

  let escenarios = "";
  for (const e of f.escenarios) {
    escenarios += `<div class="escenario"><h3>${esc(e.nombre)}</h3>
      <p><strong>Señales:</strong> ${esc(e.senales)}</p>
      <p><strong>Qué hacer:</strong> ${esc(e.que_hacer)}</p></div>`;
  }

  // Escalera de escalamiento: los cuatro niveles, con el de esta alerta resaltado
  let niveles = "";
  for (const n of f.escalamiento.niveles) {
    const esActual = n.nivel === f.escalamiento.nivel_actual;
    niveles += `<div class="paso ${esActual ? "actual" : ""}" ${esActual ? 'aria-current="step"' : ""}>
      <span class="numero">${n.nivel}</span><h3>${esc(n.quien)}</h3><p>${esc(n.rol)}</p>
      ${esActual ? '<p class="quien">Nivel de esta alerta</p>' : ""}</div>`;
  }

  let riesgos = "";
  for (const r of f.riesgos) riesgos += `<li>${esc(r)}</li>`;

  let evidencia = "";
  for (const e of f.evidencia) {
    evidencia += `<tr><td>${esc(e.dato)}</td><td>${esc(e.valor)}</td><td class="fuente-dato">${esc(e.fuente || "")}</td></tr>`;
  }

  const quien = f.escalamiento.niveles[f.escalamiento.nivel_actual - 1].quien;
  // Si la alerta comparó dos observaciones, se ofrece abrirlas una al lado de la otra
  const comparar = f.anterior_id
    ? `<a class="boton" href="#/comparar/${f.anterior_id}/${f.analisis_id}">Comparar con la observación anterior</a>` : "";

  main.innerHTML = `<div class="pagina">
    <a class="volver" href="#/alertas">${ICONOS.volver}Alertas</a>
    <div class="encabezado"><div>
        <h1>${esc(f.titulo)}</h1>
        <p>Ficha de decisión. Observación: ${esc(f.situacion.observacion)}. Análisis #${f.analisis_id}.</p></div>
      <div class="encabezado-acciones">
        <a class="boton" href="#/analisis/${f.analisis_id}">${ICONOS.imagen}Ver imagen</a>
        ${comparar}
        <button class="boton ${f.revisada ? "" : "boton-primario"}" type="button" data-revisar>
          ${f.revisada ? "Reabrir" : "Marcar revisada"}</button>
      </div></div>

    <div class="rejilla rejilla-3">
      <div class="tarjeta indicador"><div class="etiqueta">Criticidad</div>
        <div class="valor-etiqueta">${etiquetaNivel(f.criticidad.nivel)}</div>
        <div class="nota">${f.revisada ? "Revisada" : "Pendiente de revisión"}</div></div>
      <div class="tarjeta indicador"><div class="etiqueta">Prioridad</div>
        <div class="valor">${esc(f.prioridad.codigo)}</div><div class="nota">${esc(f.prioridad.plazo)}</div></div>
      <div class="tarjeta indicador"><div class="etiqueta">Nivel de escalamiento</div>
        <div class="valor">${f.escalamiento.nivel_actual} de 4</div><div class="nota">${esc(quien)}</div></div>
    </div>

    <div class="rejilla rejilla-2 separado">
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Situación detectada</h2></div>
        <p class="texto-ficha">${esc(f.situacion.texto)}</p>
        <p class="texto-ficha secundario">${esc(f.significa)}</p>
        <h3 class="titulo-guia separado">Confianza en la evidencia: ${NOMBRE_CONFIANZA[f.criticidad.confianza.nivel]}</h3>
        <ul class="lista-ficha">${motivos}</ul>
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Acción recomendada</h2><span class="sub">${esc(f.prioridad.plazo)}</span></div>
        <p class="accion-titulo">${esc(f.accion.titulo)}</p>
        <p class="texto-ficha secundario">${esc(f.accion.justificacion)}</p>
        <ol class="pasos-ficha">${pasos}</ol>
      </section>
    </div>

    <div class="rejilla ${escenarios ? "rejilla-1-2" : ""} separado">
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Recursos</h2></div>
        ${recursos ? `<ul class="lista-recursos">${recursos}</ul>` : '<p class="sub">No requiere recursos.</p>'}
      </section>
      ${escenarios ? `<section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Escenarios posibles</h2><span class="sub">cómo distinguirlos</span></div>
        <div class="escenarios">${escenarios}</div></section>` : ""}
    </div>

    <section class="tarjeta separado">
      <div class="tarjeta-cabecera"><h2>Escalamiento</h2><span class="sub">quién decide en cada nivel</span></div>
      <div class="cadena">${niveles}</div>
      <p class="texto-ficha secundario separado">${esc(f.escalamiento.condicion)}</p>
    </section>

    <div class="rejilla rejilla-2 separado">
      <section class="tarjeta"><div class="tarjeta-cabecera"><h2>Impacto esperado</h2></div>
        <p class="texto-ficha">${esc(f.impacto)}</p></section>
      <section class="tarjeta"><div class="tarjeta-cabecera"><h2>Riesgos</h2></div>
        ${riesgos ? `<ul class="lista-ficha">${riesgos}</ul>` : '<p class="sub">Sin riesgos asociados.</p>'}</section>
    </div>

    <section class="tarjeta separado">
      <div class="tarjeta-cabecera"><h2>Evidencia</h2><span class="sub">datos que sostienen la recomendación</span></div>
      <div class="tabla-envoltura"><table class="tabla tabla-evidencia">
        <thead><tr><th>Dato</th><th>Valor</th><th>Fuente</th></tr></thead>
        <tbody>${evidencia}</tbody></table></div>
    </section>

    <p class="ayuda separado">${esc(f.limites)}</p>
  </div>`;

  // Marcar revisada (o reabrir): se guarda en la API y la ficha se vuelve a dibujar con el estado nuevo
  main.querySelector("[data-revisar]").addEventListener("click", async () => {
    try {
      await api.marcarAlerta(f.alerta_id, !f.revisada);
      aviso(f.revisada ? "Alerta reabierta" : "Alerta marcada como revisada");
      al.actualizarAlertas();
      vistaFicha(main, al, alertaId);
    } catch (e) {
      aviso(e.message, "error");
    }
  });
}
