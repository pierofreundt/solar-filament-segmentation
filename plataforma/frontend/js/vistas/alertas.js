// Alertas: las que generaron las reglas (con su recomendación y botones para avisar al equipo), las
// notificaciones registradas (simuladas), la configuración de las reglas y qué pasa después de una alerta.

import { api } from "../api.js";
import { aviso, bloqueError, etiquetaNivel, ICONOS, NOMBRE_NIVEL, vacio } from "../ui.js";
import { esc, fechaLocal, fechaObs, num } from "../util.js";
import {
  ACCIONES, CADENA, CASO_REAL, CONTACTOS, EJEMPLO_ALERTA, ENLACES, NIVELES, PREGUNTAS_USO, redactarCorreo, redactarMensaje,
} from "../protocolo.js";

const TIPOS = { deteccion: "Detección", seguimiento: "Seguimiento", calidad: "Calidad" };
const CANALES = { correo: "Correo", mensaje: "Mensaje al equipo" };

// Cada pestaña es una ruta propia, así se puede enlazar directamente (por ejemplo #/alertas/reglas)
const PESTANAS = [
  { id: "alertas", nombre: "Alertas", ruta: "#/alertas",
    texto: "Lo que generaron las reglas. Desde cada alerta se avisa al equipo, se abre la imagen y se marca como revisada." },
  { id: "notificaciones", nombre: "Notificaciones", ruta: "#/alertas/notificaciones",
    texto: "Los correos y mensajes que se mandaron desde las alertas, con su texto completo." },
  { id: "reglas", nombre: "Reglas", ruta: "#/alertas/reglas",
    texto: "Cuándo se genera cada alerta. Se pueden activar, desactivar y cambiar sus umbrales." },
  { id: "respuesta", nombre: "Cómo responder", ruta: "#/alertas/respuesta",
    texto: "Qué pasa después de una alerta, quién actúa en cada paso y qué no hace Filum." },
];

const enlace = (e) => `<a href="${e.url}" target="_blank" rel="noopener">${esc(e.texto)}</a>`;

// Caso real (CASO_REAL, en protocolo.js): analiza las dos observaciones GONG en orden y abre la ficha de la
// alerta de desaparición. Si el caso ya se analizó antes, abre esa ficha sin repetir los análisis.
async function verCasoReal(boton, al) {
  const textoBoton = boton.textContent;
  boton.disabled = true;
  boton.textContent = "Buscando el caso...";
  try {
    const nombreUltima = CASO_REAL.observaciones[CASO_REAL.observaciones.length - 1].nombre;
    let alerta = null;
    // 1) ¿Ya está? Se busca entre todas las alertas, revisadas o no
    for (const a of await api.alertas(false)) {
      if (a.nombre === nombreUltima && a.regla === "desaparicion_filamento") alerta = a;
    }
    // 2) Si no está, se analizan las dos observaciones, una después de la otra (await espera cada análisis)
    if (alerta === null) {
      for (let i = 0; i < CASO_REAL.observaciones.length; i++) {
        boton.textContent = `Analizando la observación ${i + 1} de ${CASO_REAL.observaciones.length}...`;
        const r = await api.analizar(CASO_REAL.observaciones[i]);
        for (const a of r.alertas) {
          if (a.regla === "desaparicion_filamento") alerta = a;
        }
      }
      al.actualizarAlertas();
    }
    if (alerta === null) {
      // Pasa si alguien cambió o desactivó la regla en la pestaña Reglas: se dice tal cual
      aviso("Las dos observaciones quedaron en el Historial, pero con las reglas actuales no se generó la alerta de desaparición (ver la pestaña Reglas).");
      boton.disabled = false;
      boton.textContent = textoBoton;
      return;
    }
    location.hash = `#/alerta/${alerta.id}`;
  } catch (e) {
    aviso(e.message, "error");
    boton.disabled = false;
    boton.textContent = textoBoton;
  }
}

export async function vistaAlertas(main, al, pestana) {
  let pestanas = "";
  let descripcion = "";
  for (const p of PESTANAS) {
    if (p.id === pestana) {
      pestanas += `<a href="${p.ruta}" aria-current="page">${p.nombre}</a>`;
      descripcion = p.texto;
    } else {
      pestanas += `<a href="${p.ruta}">${p.nombre}</a>`;
    }
  }
  main.innerHTML = `<div class="pagina">
    <div class="encabezado"><div><h1>Alertas</h1>
      <p>Cuando un análisis cumple una regla, Filum genera una alerta. Aquí se revisa, se avisa al equipo y queda
        registrado lo que se hizo.</p></div></div>
    <nav class="pestanas" aria-label="Secciones de Alertas">${pestanas}</nav>
    <p class="descripcion-pestana">${esc(descripcion)}</p>
    <div data-contenido></div></div>`;

  const contenido = main.querySelector("[data-contenido]");
  if (pestana === "notificaciones") {
    await mostrarNotificaciones(contenido);
  } else if (pestana === "reglas") {
    await mostrarReglas(contenido);
  } else if (pestana === "respuesta") {
    mostrarRespuesta(contenido, al);
  } else {
    await mostrarAlertas(contenido, al);
  }
}

// Pestaña Alertas: lista con acciones y, al lado, cómo leerla ------------------------------------

async function mostrarAlertas(contenido, al) {
  let niveles = "";
  for (const n of NIVELES) niveles += `<li>${etiquetaNivel(n.nivel)}<span>${esc(n.texto)}</span></li>`;
  let acciones = "";
  for (const a of ACCIONES) acciones += `<li><strong>${esc(a.nombre)}</strong><span>${esc(a.texto)}</span></li>`;

  contenido.innerHTML = `<div class="rejilla-alertas">
    <section class="tarjeta">
      <div class="tarjeta-cabecera"><h2>Alertas generadas</h2>
        <div class="segmentado" role="group" aria-label="Filtro de alertas">
          <button type="button" data-filtro="1" aria-pressed="true">Pendientes</button>
          <button type="button" data-filtro="0" aria-pressed="false">Todas</button>
        </div></div>
      <div data-lista></div>
    </section>
    <section class="tarjeta">
      <div class="tarjeta-cabecera"><h2>Cómo leer esta pantalla</h2></div>
      <h3 class="titulo-guia">Niveles de una alerta</h3><ul class="lista-guia">${niveles}</ul>
      <h3 class="titulo-guia separado">Botones de cada alerta</h3><ul class="lista-guia">${acciones}</ul>
      <p class="ayuda separado">Los envíos son una simulación: quedan registrados en la pestaña Notificaciones y no
        sale ningún correo ni mensaje real.</p>
    </section></div>`;

  const estado = { pendientes: true };
  const caja = contenido.querySelector("[data-lista]");

  async function cargar() {
    caja.innerHTML = '<div class="esqueleto" style="height:160px"></div>';
    let lista;
    let notificaciones;
    try {
      const respuestas = await Promise.all([api.alertas(estado.pendientes), api.notificaciones()]);
      lista = respuestas[0];
      notificaciones = respuestas[1];
    } catch (e) {
      caja.innerHTML = bloqueError(e.message);
      return;
    }
    if (!lista.length) {
      // Sin alertas, la pantalla explica por qué y ofrece dos análisis reales que sí generan una: una imagen
      // de ejemplo (EJEMPLO_ALERTA, sin internet) y el caso real de 2013 (CASO_REAL, con internet).
      // Los dos quedan guardados en el Historial como cualquier otro análisis.
      const titulo = estado.pendientes ? "No hay alertas pendientes" : "Todavía no hay alertas";
      const texto = "Ningún análisis cumplió una regla con los umbrales actuales. Para ver cómo funciona una alerta, "
        + "analiza la imagen de ejemplo (genera una alerta de atención) o el caso real de una erupción de 2013 (genera "
        + "una alerta prioritaria y necesita internet). Son análisis reales y quedan en el Historial.";
      caja.innerHTML = vacio(titulo, texto, `<div class="acciones-vacio">
        <button class="boton boton-primario" type="button" data-ejemplo>Analizar imagen de ejemplo</button>
        <button class="boton" type="button" data-caso>Ver el caso real de 2013</button></div>`);
      caja.querySelector("[data-caso]").addEventListener("click", (ev) => verCasoReal(ev.currentTarget, al));
      caja.querySelector("[data-ejemplo]").addEventListener("click", async (ev) => {
        const boton = ev.currentTarget;
        boton.disabled = true;
        boton.textContent = "Analizando...";
        try {
          const r = await api.analizar(EJEMPLO_ALERTA);
          if (r.alertas.length === 0) {
            // Pasa si alguien subió los umbrales en la pestaña Reglas: se dice tal cual
            aviso(`Análisis #${r.id} guardado, sin alertas con los umbrales actuales (ver la pestaña Reglas).`);
          } else if (r.alertas.length === 1) {
            aviso(`Análisis #${r.id} guardado: generó 1 alerta.`);
          } else {
            aviso(`Análisis #${r.id} guardado: generó ${r.alertas.length} alertas.`);
          }
          al.actualizarAlertas();   // número del menú
          cargar();                 // vuelve a pedir la lista: ahora aparece la alerta con sus botones
        } catch (e) {
          aviso(e.message, "error");
          boton.disabled = false;
          boton.textContent = "Analizar imagen de ejemplo";
        }
      });
      return;
    }
    // Notificaciones agrupadas por alerta, para mostrar debajo de cada una a quién se avisó
    const porAlerta = {};
    for (const n of notificaciones) {
      if (!porAlerta[n.alerta_id]) porAlerta[n.alerta_id] = [];
      porAlerta[n.alerta_id].push(n);
    }
    let html = "";
    for (const a of lista) html += htmlAlerta(a, porAlerta[a.id] || []);
    caja.innerHTML = html;

    for (const boton of caja.querySelectorAll("[data-enviar]")) {
      boton.addEventListener("click", () => {
        let alerta = null;
        for (const a of lista) {
          if (a.id === Number(boton.dataset.alerta)) alerta = a;
        }
        abrirEnvio(boton.dataset.enviar, alerta, cargar);
      });
    }
    for (const boton of caja.querySelectorAll("[data-revisar]")) {
      boton.addEventListener("click", async () => {
        try {
          await api.marcarAlerta(Number(boton.dataset.revisar), boton.dataset.estado === "1");
          aviso(boton.dataset.estado === "1" ? "Alerta marcada como revisada" : "Alerta reabierta");
          al.actualizarAlertas();
          cargar();
        } catch (e) {
          aviso(e.message, "error");
        }
      });
    }
  }

  for (const boton of contenido.querySelectorAll("[data-filtro]")) {
    boton.addEventListener("click", () => {
      estado.pendientes = boton.dataset.filtro === "1";
      for (const otro of contenido.querySelectorAll("[data-filtro]")) otro.setAttribute("aria-pressed", String(otro === boton));
      cargar();
    });
  }
  await cargar();
}

function htmlAlerta(a, avisos) {
  let lineaAvisos = "";
  if (avisos.length) {
    const partes = [];
    for (const n of avisos) partes.push(`${CANALES[n.canal].toLowerCase()} a ${esc(n.destinatario)} (${esc(fechaLocal(n.creado))})`);
    lineaAvisos = `<p class="notificada">${ICONOS.bueno}Avisada por ${partes.join("; ")}. Simulación.</p>`;
  }
  // a.recomendacion: resumen de la ficha (acción, prioridad, plazo y quién actúa), lo agrega la API a cada alerta
  const rec = a.recomendacion;
  // Una prioritaria sin revisar es lo más urgente: su icono late y su botón de recomendación es el principal
  const urgente = !a.revisada && a.nivel === "prioritaria";
  return `<div class="alerta ${a.revisada ? "revisada" : ""}">
    <div class="alerta-icono ${a.nivel} ${urgente ? "latiendo" : ""}">${ICONOS[a.nivel] || ""}</div>
    <div class="alerta-cuerpo">
      <h3>${esc(a.titulo)} ${etiquetaNivel(a.nivel)}</h3>
      <p>${esc(a.detalle)}</p>
      <p class="recomendacion-linea"><strong>${esc(rec.accion)}.</strong> Prioridad ${esc(rec.prioridad)},
        ${esc(rec.plazo.toLowerCase())}. Actúa: ${esc(rec.quien)}.</p>
      <div class="alerta-meta">Análisis #${a.analisis_id}, observación ${esc(fechaObs(a.fecha_obs))}.
        Generada ${esc(fechaLocal(a.creado))}.</div>
      <div class="acciones-alerta">
        <a class="boton boton-chico ${urgente ? "boton-primario" : ""}" href="#/alerta/${a.id}">${ICONOS.ficha}Ver recomendación</a>
        <button class="boton boton-chico" type="button" data-enviar="mensaje" data-alerta="${a.id}">${ICONOS.mensaje}Mandar alerta al equipo</button>
        <button class="boton boton-chico" type="button" data-enviar="correo" data-alerta="${a.id}">${ICONOS.correo}Escribir correo</button>
        <a class="boton boton-chico" href="#/analisis/${a.analisis_id}">${ICONOS.imagen}Ver imagen</a>
      </div>
      ${lineaAvisos}
    </div>
    <div class="alerta-revisar"><button class="boton boton-chico" type="button" data-revisar="${a.id}" data-estado="${a.revisada ? 0 : 1}">
      ${a.revisada ? "Reabrir" : "Marcar revisada"}</button></div>
  </div>`;
}

// Diálogo para escribir el correo o el mensaje de una alerta. Al enviar, la API lo registra como
// notificación simulada (no sale nada del sistema) y la lista se vuelve a cargar con alTerminar.
async function abrirEnvio(canal, alerta, alTerminar) {
  const esCorreo = canal === "correo";
  // El borrador lleva la acción, los pasos y el escalamiento de la ficha de decisión, que se pide a la API
  let ficha;
  try {
    ficha = await api.recomendacion(alerta.id);
  } catch (e) {
    aviso(e.message, "error");
    return;
  }
  const direccion = `${location.origin}${location.pathname}`;
  const datos = {
    titulo: alerta.titulo,
    nivel: NOMBRE_NIVEL[alerta.nivel] || alerta.nivel,
    detalle: alerta.detalle,
    analisisId: alerta.analisis_id,
    observacion: fechaObs(alerta.fecha_obs),
    enlace: `${direccion}#/analisis/${alerta.analisis_id}`,
    enlaceFicha: `${direccion}#/alerta/${alerta.id}`,
  };
  let asunto = "";
  let mensaje = "";
  if (esCorreo) {
    const borrador = redactarCorreo(datos, ficha);
    asunto = borrador.asunto;
    mensaje = borrador.mensaje;
  } else {
    mensaje = redactarMensaje(datos, ficha);
  }
  // El último destinatario usado se recuerda en este navegador (localStorage)
  const destinatario = localStorage.getItem(`filum.destinatario.${canal}`) || CONTACTOS[canal];

  const dialogo = document.createElement("dialog");
  dialogo.className = "dialogo dialogo-ancho";
  dialogo.innerHTML = `<form method="dialog" class="envio">
    <h2>${esCorreo ? "Escribir correo" : "Mandar alerta al equipo"}</h2>
    <p>${esCorreo ? "Correo al responsable del monitoreo, con la situación, la acción recomendada y los pasos a seguir."
    : "Mensaje corto al canal del equipo de guardia."} Es una simulación: queda registrado en Notificaciones y no se envía nada.</p>
    <div class="campo"><label for="envio-para">Para</label>
      <input class="entrada" id="envio-para" name="para" required minlength="3" maxlength="200" value="${esc(destinatario)}"></div>
    ${esCorreo ? `<div class="campo"><label for="envio-asunto">Asunto</label>
      <input class="entrada" id="envio-asunto" name="asunto" maxlength="200" value="${esc(asunto)}"></div>` : ""}
    <div class="campo"><label for="envio-mensaje">Mensaje</label>
      <textarea class="entrada" id="envio-mensaje" name="mensaje" rows="${esCorreo ? 14 : 5}" required maxlength="4000">${esc(mensaje)}</textarea></div>
    <div class="dialogo-acciones">
      <button class="boton" value="cancelar" formnovalidate>Cancelar</button>
      <button class="boton boton-primario" value="enviar">Enviar (simulación)</button>
    </div>
  </form>`;
  document.body.appendChild(dialogo);

  // "close" llega al cerrar con un botón (returnValue = value del botón) o con Escape (returnValue vacío)
  dialogo.addEventListener("close", async () => {
    const formulario = dialogo.querySelector("form");
    const envio = {
      canal: canal,
      destinatario: formulario.para.value.trim(),
      asunto: esCorreo ? formulario.asunto.value.trim() : "",
      mensaje: formulario.mensaje.value.trim(),
    };
    const confirmado = dialogo.returnValue === "enviar";
    dialogo.remove();
    if (!confirmado) return;
    try {
      await api.notificar(alerta.id, envio);
      localStorage.setItem(`filum.destinatario.${canal}`, envio.destinatario);
      aviso(`${esCorreo ? "Correo" : "Mensaje"} para ${envio.destinatario} registrado. Simulación: no se envió nada.`);
      alTerminar();
    } catch (e) {
      aviso(e.campos && e.campos.length ? `${e.message}: ${e.campos.join("; ")}` : e.message, "error");
    }
  });
  dialogo.showModal();
}

// Pestaña Notificaciones ----------------------------------------------------------------------

async function mostrarNotificaciones(contenido) {
  contenido.innerHTML = `<section class="tarjeta">
    <div class="tarjeta-cabecera"><h2>Notificaciones enviadas</h2><span class="sub">simulación</span></div>
    <p class="nota-tarjeta">Cada correo o mensaje que se manda desde una alerta queda registrado aquí. No sale nada del
      sistema: en una instalación real, en este punto se conectaría un servidor de correo o un servicio de mensajería.</p>
    <div data-lista></div></section>`;
  const caja = contenido.querySelector("[data-lista]");
  let lista;
  try {
    lista = await api.notificaciones();
  } catch (e) {
    caja.innerHTML = bloqueError(e.message);
    return;
  }
  if (!lista.length) {
    caja.innerHTML = vacio("Todavía no se envió ninguna notificación",
      "En la pestaña Alertas, usa Mandar alerta al equipo o Escribir correo en una alerta.");
    return;
  }
  let html = "";
  for (const n of lista) {
    const icono = n.canal === "correo" ? ICONOS.correo : ICONOS.mensaje;
    const asunto = n.asunto ? `<p><strong>Asunto:</strong> ${esc(n.asunto)}</p>` : "";
    html += `<div class="alerta">
      <div class="alerta-icono informativa">${icono}</div>
      <div class="alerta-cuerpo">
        <h3>${esc(CANALES[n.canal] || n.canal)} a ${esc(n.destinatario)}</h3>
        <div class="alerta-meta">${esc(fechaLocal(n.creado))}. Alerta: ${esc(n.titulo)}
          (${esc(NOMBRE_NIVEL[n.nivel] || n.nivel)}), análisis <a href="#/analisis/${n.analisis_id}">#${n.analisis_id}</a>.</div>
        ${asunto}
        <details class="protocolo"><summary>Ver el texto</summary><pre class="texto-mensaje">${esc(n.mensaje)}</pre></details>
      </div></div>`;
  }
  caja.innerHTML = html;
}

// Pestaña Reglas --------------------------------------------------------------------------------

async function mostrarReglas(contenido) {
  contenido.innerHTML = `<section class="tarjeta">
    <div class="tarjeta-cabecera"><h2>Reglas</h2><span class="sub">se aplican a los análisis nuevos</span></div>
    <div data-reglas></div></section>`;
  const caja = contenido.querySelector("[data-reglas]");
  let reglas;
  try {
    reglas = await api.reglas();
  } catch (e) {
    caja.innerHTML = bloqueError(e.message);
    return;
  }
  let html = "";
  for (const r of reglas) {
    let campoExtra = "";
    if (r.extra !== null && r.extra !== undefined) {
      campoExtra = `<div class="campo"><label>Ventana (${esc(r.extra_unidad || "")})</label>
        <input class="entrada" type="number" name="extra" step="any" min="0" value="${r.extra}"></div>`;
    }
    html += `<form class="regla" data-regla="${r.id}">
      <label class="interruptor" title="Activar o desactivar">
        <input type="checkbox" name="activa" ${r.activa ? "checked" : ""} aria-label="Activar ${esc(r.nombre)}"><span></span>
      </label>
      <div>
        <h3>${esc(r.nombre)} <span class="etiqueta-tipo">${TIPOS[r.tipo]}</span> ${etiquetaNivel(r.nivel)}</h3>
        <p>${esc(r.descripcion)}</p>
        ${guiaRegla(r.guia)}
        <div class="regla-campos">
          <div class="campo"><label>Umbral (${esc(r.unidad)})</label>
            <input class="entrada" type="number" name="valor" step="any" min="0" value="${r.valor}" required></div>
          ${campoExtra}
          <button class="boton boton-chico" type="submit">Guardar</button>
          <button class="boton boton-chico" type="button" data-defecto="${r.valor_defecto}">Valor por defecto (${num(r.valor_defecto, r.valor_defecto % 1 ? 1 : 0)})</button>
        </div>
      </div>
    </form>`;
  }
  caja.innerHTML = html;

  for (const f of caja.querySelectorAll("[data-regla]")) {
    f.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const datos = { activa: f.activa.checked, valor: Number(f.valor.value) };
      if (f.extra) datos.extra = Number(f.extra.value);
      try {
        await api.guardarRegla(f.dataset.regla, datos);
        aviso("Regla guardada. Se aplicará a los próximos análisis.");
      } catch (e) {
        aviso(e.campos && e.campos.length ? `${e.message}: ${e.campos.join("; ")}` : e.message, "error");
      }
    });
    f.activa.addEventListener("change", () => f.requestSubmit());
    f.querySelector("[data-defecto]").addEventListener("click", (ev) => {
      f.valor.value = ev.currentTarget.dataset.defecto;
      f.requestSubmit();
    });
  }
}

// Desplegable "Qué hacer" de una regla. r.guia lo manda la API (/api/reglas, desde recomendaciones.py),
// así la pestaña Reglas y la ficha de decisión dicen siempre lo mismo.
function guiaRegla(guia) {
  let pasos = "";
  for (const p of guia.pasos) pasos += `<li>${esc(p)}</li>`;
  return `<details class="protocolo"><summary>Qué hacer</summary><p>${esc(guia.significa)}</p>
    <p><strong>Acción recomendada:</strong> ${esc(guia.accion)}.</p><ol>${pasos}</ol></details>`;
}

// Pestaña Cómo responder ------------------------------------------------------------------------

function mostrarRespuesta(contenido, al) {
  let pasos = "";
  for (let i = 0; i < CADENA.length; i++) {
    const c = CADENA[i];
    pasos += `<div class="paso"><span class="numero">${i + 1}</span>
      <h3>${esc(c.titulo)}</h3><p>${esc(c.texto)}</p><p class="quien">${esc(c.quien)}</p></div>`;
  }
  let preguntas = "";
  for (const p of PREGUNTAS_USO) {
    let respuestas = "";
    for (const r of p.respuestas) respuestas += `<p>${esc(r)}</p>`;
    preguntas += `<div><h3>${esc(p.pregunta)}</h3>${respuestas}</div>`;
  }
  let caso = "";
  for (const p of CASO_REAL.parrafos) caso += `<p>${esc(p)}</p>`;
  const fuentesCaso = [];
  for (const f of CASO_REAL.fuentes) fuentesCaso.push(enlace(f));
  contenido.innerHTML = `
    <section class="tarjeta">
      <div class="tarjeta-cabecera"><h2>Cadena de respuesta</h2><span class="sub">qué pasa después de una alerta</span></div>
      <div class="cadena">${pasos}</div>
      <p class="ayuda separado">Fuentes para confirmar: ${enlace(ENLACES.sdo)}, ${enlace(ENLACES.soho)}, ${enlace(ENLACES.swpc)}
        y ${enlace(ENLACES.esa)}.</p>
    </section>
    <section class="tarjeta separado">
      <div class="tarjeta-cabecera"><h2>${esc(CASO_REAL.titulo)}</h2><span class="sub">necesita conexión a internet</span></div>
      <div class="texto-largo">${caso}</div>
      <p class="ayuda separado">Fuentes: ${fuentesCaso.join(", ")}.</p>
      <div class="separado"><button class="boton boton-primario" type="button" data-caso>Analizar las dos observaciones y ver la ficha</button></div>
    </section>
    <section class="tarjeta separado"><div class="preguntas-uso">${preguntas}</div></section>
    <section class="conceptos separado">
      <div class="tarjeta concepto"><h3>Detección</h3><p>Encontrar filamentos en una imagen. Es lo que hace la U-Net y lo que se evaluó con métricas.</p>
        <div class="estado-concepto"><span class="etiqueta-estado bueno">${ICONOS.bueno}Incluido</span></div></div>
      <div class="tarjeta concepto"><h3>Seguimiento</h3><p>Comparar observaciones cercanas en el tiempo para notar cambios, como la desaparición de un filamento extenso o una disminución marcada del área.</p>
        <div class="estado-concepto"><span class="etiqueta-estado bueno">${ICONOS.bueno}Incluido, con reglas simples</span></div></div>
      <div class="tarjeta concepto"><h3>Predicción</h3><p>Anticipar una erupción o una eyección de masa coronal. Requiere otros datos y una validación específica.</p>
        <div class="estado-concepto"><span class="etiqueta-estado">${ICONOS.informativa}No incluido</span></div></div>
    </section>`;
  contenido.querySelector("[data-caso]").addEventListener("click", (ev) => verCasoReal(ev.currentTarget, al));
}
