// Vista principal: elegir una imagen, ejecutar el modelo y revisar el resultado.

import { api } from "../api.js";
import { aviso, bloqueError, htmlResultado, opcionesVisor, vacio } from "../ui.js";
import { esc, fechaObs, horaUTC } from "../util.js";
import { crearVisor } from "../visor.js";

const FUENTES = [
  { id: "referencia", corto: "Anotadas" },
  { id: "gong", corto: "GONG" },
  { id: "demostracion", corto: "Demo" },
  { id: "subida", corto: "Cargar" },
];
const SITIOS = ["Big Bear (EE. UU.)", "Cerro Tololo (Chile)", "El Teide (España)", "Learmonth (Australia)", "Mauna Loa (EE. UU.)", "Udaipur (India)"];
const POR_PAGINA = 60;

export async function vistaAnalizar(main, al) {
  const estado = {
    fuente: sessionStorage.getItem("filum.fuente") || "referencia",
    metodo: "unet",
    seleccion: null,
    imagenes: [],
    mostradas: POR_PAGINA,
    sitio: "",
    fecha: new Date().toISOString().slice(0, 10),
    descripcion: {},
    ocupado: false,
  };

  main.innerHTML = `
    <div class="pagina">
      <div class="encabezado">
        <div>
          <h1>Analizar</h1>
          <p>Elige una imagen H-alfa de disco completo, ejecuta la U-Net y revisa los filamentos detectados.</p>
        </div>
      </div>
      <div class="analizar">
        <div class="panel-fuentes">
          <section class="tarjeta">
            <div class="campo">
              <span class="rotulo" id="rotulo-fuente">Fuente de la imagen</span>
              <div class="segmentado segmentado-ancho" role="group" aria-labelledby="rotulo-fuente" data-fuentes></div>
            </div>
            <p class="procedencia separado" data-procedencia></p>
            <div data-controles class="separado"></div>
            <div class="lista-imagenes separado" data-lista></div>
          </section>
          <section class="tarjeta">
            <div class="campo">
              <span class="rotulo" id="rotulo-metodo">Método</span>
              <div class="segmentado segmentado-ancho" role="group" aria-labelledby="rotulo-metodo" data-metodos>
                <button type="button" data-metodo="unet" aria-pressed="true">U-Net</button>
                <button type="button" data-metodo="clasico" aria-pressed="false">Clásico (etapa 1)</button>
              </div>
            </div>
            <details class="separado" data-avanzado>
              <summary class="ayuda" style="cursor:pointer">Parámetros de post-proceso</summary>
              <div class="rejilla separado" style="grid-template-columns:repeat(3,minmax(0,1fr));gap:8px">
                <div class="campo"><label for="p-umbral">Umbral</label><input class="entrada" id="p-umbral" type="number" min="0.05" max="0.95" step="0.05"></div>
                <div class="campo"><label for="p-cierre">Cierre (px)</label><input class="entrada" id="p-cierre" type="number" min="0" max="41" step="2"></div>
                <div class="campo"><label for="p-area">Área mín.</label><input class="entrada" id="p-area" type="number" min="0" max="20000" step="10"></div>
              </div>
              <p class="ayuda separado">Valores elegidos en validación. Cambiarlos solo afecta a este análisis.</p>
            </details>
            <button class="boton boton-primario separado" style="width:100%" data-analizar disabled>Analizar imagen</button>
            <p class="ayuda separado" data-mensaje-seleccion>Selecciona una imagen.</p>
          </section>
        </div>
        <div>
          <section class="tarjeta visor-tarjeta" data-visor></section>
          <div class="resultado" data-resultado></div>
        </div>
      </div>
    </div>`;

  const q = (s) => main.querySelector(s);
  const visor = crearVisor(q("[data-visor]"));

  // Valores por defecto del post-proceso (los elige el notebook en validación)
  try {
    const modelo = await api.modelo();
    q("#p-umbral").value = modelo.postproceso.umbral;
    q("#p-cierre").value = modelo.postproceso.k_cierre;
    q("#p-area").value = modelo.postproceso.area_min;
    estado.porDefecto = modelo.postproceso;
  } catch {
    /* si falla, el backend usará sus valores */
  }

  try {
    const fuentes = await api.fuentes();
    for (const f of fuentes) estado.descripcion[f.id] = f;
  } catch (e) {
    q("[data-lista]").innerHTML = bloqueError(e.message);
  }

  function pintarFuentes() {
    const cont = q("[data-fuentes]");
    cont.innerHTML = "";
    for (const f of FUENTES) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = f.corto;
      b.title = estado.descripcion[f.id] ? estado.descripcion[f.id].titulo : f.corto;
      b.setAttribute("aria-pressed", String(estado.fuente === f.id));
      b.disabled = estado.descripcion[f.id] ? !estado.descripcion[f.id].disponible : false;
      b.addEventListener("click", () => cambiarFuente(f.id));
      cont.appendChild(b);
    }
    const d = estado.descripcion[estado.fuente];
    q("[data-procedencia]").innerHTML = d ? `<strong>${esc(d.titulo)}.</strong> ${esc(d.detalle)}<br>Procedencia: ${esc(d.procedencia)}.` : "";
  }

  function pintarControles() {
    const c = q("[data-controles]");
    if (estado.fuente === "gong") {
      c.innerHTML = `
        <div class="campo"><label for="fecha-gong">Día de observación (UTC)</label>
          <input class="entrada" type="date" id="fecha-gong" value="${estado.fecha}" max="${new Date().toISOString().slice(0, 10)}" min="2010-06-01"></div>
        <div class="chips separado" data-sitios>
          <button type="button" class="chip" data-sitio="" aria-pressed="${estado.sitio === ""}">Todas</button>
          ${SITIOS.map((s) => `<button type="button" class="chip" data-sitio="${esc(s)}" aria-pressed="${estado.sitio === s}">${esc(s.split(" (")[0])}</button>`).join("")}
        </div>`;
      c.querySelector("#fecha-gong").addEventListener("change", (ev) => { estado.fecha = ev.target.value; cargarLista(); });
      c.querySelectorAll("[data-sitio]").forEach((b) => b.addEventListener("click", () => {
        estado.sitio = b.dataset.sitio;
        estado.mostradas = POR_PAGINA;
        pintarControles();
        pintarLista();
      }));
    } else if (estado.fuente === "subida") {
      c.innerHTML = `
        <label class="zona-carga" data-zona tabindex="0">
          <strong>Arrastra una imagen o haz clic para elegirla</strong>
          JPEG o PNG de disco completo, de 512 a 4096 px por lado, hasta 15 MB.
          <input type="file" accept="image/jpeg,image/png" hidden data-archivo>
        </label>
        <div data-error-subida class="separado"></div>`;
      const zona = c.querySelector("[data-zona]");
      const entrada = c.querySelector("[data-archivo]");
      entrada.addEventListener("change", () => entrada.files[0] && subir(entrada.files[0]));
      zona.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); entrada.click(); } });
      zona.addEventListener("dragover", (ev) => { ev.preventDefault(); zona.classList.add("encima"); });
      zona.addEventListener("dragleave", () => zona.classList.remove("encima"));
      zona.addEventListener("drop", (ev) => {
        ev.preventDefault();
        zona.classList.remove("encima");
        if (ev.dataTransfer.files[0]) subir(ev.dataTransfer.files[0]);
      });
    } else {
      c.innerHTML = "";
    }
  }

  async function subir(archivo) {
    const err = q("[data-error-subida]");
    err.innerHTML = "";
    visor.procesando(true, "Subiendo imagen", "Validando formato y dimensiones");
    try {
      const meta = await api.subir(archivo);
      aviso("Imagen cargada correctamente");
      await cargarLista();
      seleccionar(meta);
    } catch (e) {
      err.innerHTML = bloqueError(e.message);
      aviso(e.message, "error");
    } finally {
      visor.procesando(false);
    }
  }

  async function cambiarFuente(fuente) {
    estado.fuente = fuente;
    estado.seleccion = null;
    estado.mostradas = POR_PAGINA;
    sessionStorage.setItem("filum.fuente", fuente);
    pintarFuentes();
    pintarControles();
    actualizarBoton();
    await cargarLista();
  }

  async function cargarLista() {
    const lista = q("[data-lista]");
    lista.innerHTML = `<div class="galeria">${'<div class="esqueleto" style="aspect-ratio:1"></div>'.repeat(9)}</div>`;
    try {
      const datos = await api.imagenes(estado.fuente, estado.fuente === "gong" ? estado.fecha : undefined);
      estado.imagenes = datos.imagenes;
      pintarLista();
    } catch (e) {
      estado.imagenes = [];
      const sugerencia = estado.fuente === "gong" ? " Puedes usar las imágenes de demostración, que funcionan sin conexión." : "";
      lista.innerHTML = bloqueError(e.message + sugerencia);
    }
  }

  function pintarLista() {
    const lista = q("[data-lista]");
    let imagenes = estado.imagenes;
    if (estado.fuente === "gong" && estado.sitio) imagenes = imagenes.filter((i) => i.sitio === estado.sitio);
    if (!imagenes.length) {
      const textos = {
        gong: ["Sin imágenes para este día", "El archivo de GONG no tiene observaciones para la fecha o estación elegida."],
        subida: ["Todavía no cargaste imágenes", "Las imágenes que cargues quedan disponibles aquí para analizarlas otra vez."],
      };
      const t = textos[estado.fuente] || ["Sin imágenes", "No se encontraron imágenes en esta fuente."];
      lista.innerHTML = vacio(t[0], t[1]);
      return;
    }
    const visibles = imagenes.slice(0, estado.mostradas);
    if (estado.fuente === "gong") {
      lista.innerHTML = `<div class="filas-gong">${visibles.map((i) => `
        <button type="button" data-nombre="${esc(i.nombre)}" aria-pressed="${estado.seleccion && estado.seleccion.nombre === i.nombre}">
          <span>${horaUTC(i.fecha_obs)}</span><span class="sitio">${esc(i.sitio)}</span></button>`).join("")}</div>`;
    } else {
      lista.innerHTML = `<div class="galeria">${visibles.map((i) => `
        <button type="button" data-nombre="${esc(i.nombre)}" aria-pressed="${estado.seleccion && estado.seleccion.nombre === i.nombre}"
          aria-label="${esc(i.nombre_original || i.nombre)}">
          <img loading="lazy" src="${api.miniatura(estado.fuente, i.nombre)}" alt="">
          <span>${esc(i.fecha_obs ? i.fecha_obs.slice(0, 10) : (i.nombre_original || "").slice(0, 16))}</span></button>`).join("")}</div>`;
    }
    if (imagenes.length > estado.mostradas) {
      const mas = document.createElement("button");
      mas.className = "boton boton-chico separado";
      mas.style.width = "100%";
      mas.textContent = `Mostrar más (${imagenes.length - estado.mostradas} restantes)`;
      mas.addEventListener("click", () => { estado.mostradas += POR_PAGINA; pintarLista(); });
      lista.appendChild(mas);
    }
    lista.querySelectorAll("[data-nombre]").forEach((b) => b.addEventListener("click", () => {
      const img = imagenes.find((i) => i.nombre === b.dataset.nombre);
      seleccionar(img);
    }));
  }

  async function seleccionar(img) {
    estado.seleccion = img;
    main.querySelectorAll("[data-lista] [data-nombre]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.nombre === img.nombre)));
    actualizarBoton();
    q("[data-resultado]").innerHTML = "";
    const titulo = `${esc(img.nombre_original || img.nombre)}<span>${esc(fechaObs(img.fecha_obs))}${img.sitio && img.sitio !== "Desconocido" ? `, ${esc(img.sitio)}` : ""}</span>`;
    if (estado.fuente === "gong") visor.procesando(true, "Descargando de GONG", "La imagen se guarda en caché para la próxima vez");
    try {
      await visor.mostrarOriginal(`${api.miniatura(estado.fuente, img.nombre)}?lado=1024`, titulo);
    } catch {
      aviso("No se pudo cargar la vista previa de la imagen", "error");
    } finally {
      visor.procesando(false);
    }
  }

  function actualizarBoton() {
    q("[data-analizar]").disabled = !estado.seleccion || estado.ocupado;
    const msg = q("[data-mensaje-seleccion]");
    if (estado.seleccion) {
      msg.textContent = estado.fuente === "referencia"
        ? "Esta imagen tiene anotación: se calcularán Dice, IoU, precision, recall y PQ."
        : "Sin anotación de referencia: se mostrarán indicadores de la detección.";
    } else {
      msg.textContent = "Selecciona una imagen.";
    }
  }

  q("[data-metodos]").querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
    estado.metodo = b.dataset.metodo;
    q("[data-metodos]").querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    q("[data-avanzado]").hidden = estado.metodo !== "unet";
  }));

  q("[data-analizar]").addEventListener("click", async () => {
    if (!estado.seleccion) return;
    estado.ocupado = true;
    actualizarBoton();
    const datos = { fuente: estado.fuente, nombre: estado.seleccion.nombre, metodo: estado.metodo };
    if (estado.metodo === "unet" && estado.porDefecto) {
      const u = Number(q("#p-umbral").value);
      const k = Number(q("#p-cierre").value);
      const a = Number(q("#p-area").value);
      if (u !== estado.porDefecto.umbral) datos.umbral = u;
      if (k !== estado.porDefecto.k_cierre) datos.k_cierre = k;
      if (a !== estado.porDefecto.area_min) datos.area_min = a;
    }
    visor.procesando(true, estado.metodo === "unet" ? "Ejecutando la U-Net" : "Ejecutando el método clásico",
      estado.fuente === "gong" ? "Descarga y análisis, unos segundos en CPU" : "Unos segundos en CPU");
    try {
      const a = await api.analizar(datos);
      await visor.mostrarResultado(opcionesVisor(a));
      q("[data-resultado]").innerHTML = htmlResultado(a) +
        `<p class="ayuda">Guardado como análisis #${a.id}. <a href="#/analisis/${a.id}">Abrir en el historial</a></p>`;
      aviso(`Análisis #${a.id} guardado: ${a.n_filamentos} filamentos${a.alertas.length ? `, ${a.alertas.length} alerta(s)` : ""}`);
      al.actualizarAlertas();
    } catch (e) {
      q("[data-resultado]").innerHTML = bloqueError(e.message);
      aviso(e.message, "error");
    } finally {
      visor.procesando(false);
      estado.ocupado = false;
      actualizarBoton();
    }
  });

  pintarFuentes();
  pintarControles();
  await cargarLista();
}
