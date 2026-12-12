// Arranque de la interfaz: enrutador por hash, menú móvil, estado del modelo y contador de alertas.

import { api } from "./api.js";
import { bloqueError } from "./ui.js";
import { vistaAlertas } from "./vistas/alertas.js";
import { vistaAnalizar } from "./vistas/analizar.js";
import { vistaFicha } from "./vistas/ficha.js";
import { vistaComparar, vistaDetalle, vistaHistorial } from "./vistas/historial.js";
import { vistaInstitucional } from "./vistas/institucional.js";
import { vistaModelo } from "./vistas/modelo.js";
import { vistaPanel } from "./vistas/panel.js";

const main = document.getElementById("contenido");
const barra = document.getElementById("barra");
const cortina = document.getElementById("cortina");
const botonMenu = document.getElementById("abrir-menu");

const acciones = {
  async actualizarAlertas() {
    try {
      const pendientes = await api.alertas(true);
      const insignia = document.getElementById("insignia-alertas");
      insignia.hidden = pendientes.length === 0;
      insignia.textContent = pendientes.length > 99 ? "99+" : String(pendientes.length);
    } catch {
      /* el contador no es crítico */
    }
  },
};

const RUTAS = [
  { patron: /^\/?$/, id: "panel", titulo: "Panel", vista: () => vistaPanel(main) },
  { patron: /^\/analizar$/, id: "analizar", titulo: "Analizar", vista: () => vistaAnalizar(main, acciones) },
  { patron: /^\/historial$/, id: "historial", titulo: "Historial", vista: () => vistaHistorial(main, acciones) },
  { patron: /^\/analisis\/(\d+)$/, id: "historial", titulo: "Análisis", vista: (m) => vistaDetalle(main, acciones, Number(m[1])) },
  { patron: /^\/comparar\/(\d+)\/(\d+)$/, id: "historial", titulo: "Comparar", vista: (m) => vistaComparar(main, acciones, Number(m[1]), Number(m[2])) },
  // Alertas tiene pestañas: /alertas, /alertas/notificaciones, /alertas/reglas y /alertas/respuesta
  { patron: /^\/alertas(?:\/(notificaciones|reglas|respuesta))?$/, id: "alertas", titulo: "Alertas",
    vista: (m) => vistaAlertas(main, acciones, m[1] || "alertas") },
  // Ficha de decisión de una alerta (en el menú queda marcada la sección Alertas)
  { patron: /^\/alerta\/(\d+)$/, id: "alertas", titulo: "Recomendación", vista: (m) => vistaFicha(main, acciones, Number(m[1])) },
  { patron: /^\/modelo$/, id: "modelo", titulo: "Modelo", vista: () => vistaModelo(main) },
  { patron: /^\/institucional$/, id: "institucional", titulo: "Institucional", vista: () => vistaInstitucional(main) },
];

async function navegar() {
  const ruta = location.hash.replace(/^#/, "") || "/";
  let encontrada = null;
  let coincidencia = null;
  for (const r of RUTAS) {
    coincidencia = r.patron.exec(ruta);
    if (coincidencia) { encontrada = r; break; }
  }
  cerrarMenu();
  document.querySelectorAll(".barra-nav a").forEach((a) => {
    a.classList.toggle("activa", encontrada !== null && a.dataset.ruta === encontrada.id);
    if (encontrada !== null && a.dataset.ruta === encontrada.id) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  if (!encontrada) {
    main.innerHTML = `<div class="pagina">${bloqueError("La página no existe.")}<p class="separado"><a href="#/">Volver al panel</a></p></div>`;
    return;
  }
  document.title = `${encontrada.titulo} | Filum`;
  // Volver al inicio: en escritorio se desplaza el panel (main); en teléfono, la página entera
  window.scrollTo(0, 0);
  main.scrollTop = 0;
  try {
    await encontrada.vista(coincidencia);
  } catch (e) {
    main.innerHTML = `<div class="pagina">${bloqueError(`No se pudo mostrar la página: ${e.message}`)}</div>`;
  }
  main.focus({ preventScroll: true });
}

function abrirMenu() {
  barra.classList.add("abierta");
  cortina.hidden = false;
  botonMenu.setAttribute("aria-expanded", "true");
}

function cerrarMenu() {
  barra.classList.remove("abierta");
  cortina.hidden = true;
  botonMenu.setAttribute("aria-expanded", "false");
}

async function estadoServicio() {
  const caja = document.getElementById("estado-modelo");
  try {
    const s = await api.salud();
    caja.classList.toggle("ok", s.modelo_cargado);
    caja.classList.toggle("error", !s.modelo_cargado);
    caja.querySelector(".texto").textContent = s.modelo_cargado ? "Modelo listo" : "Modelo no disponible";
    caja.title = s.modelo_cargado ? `Versión ${s.version}` : s.error_modelo || "";
  } catch {
    caja.classList.remove("ok");
    caja.classList.add("error");
    caja.querySelector(".texto").textContent = "Sin conexión con la API";
  }
}

botonMenu.addEventListener("click", abrirMenu);
cortina.addEventListener("click", cerrarMenu);
document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") cerrarMenu(); });
window.addEventListener("hashchange", navegar);
// Al recargar (F5), el navegador intenta devolver la página al desplazamiento anterior y podía dejarla
// unos píxeles corrida. navegar() ya sube al inicio en cada cambio de página (el panel en escritorio,
// la página en teléfono), así que el desplazamiento lo maneja la aplicación ("manual") y no el navegador.
history.scrollRestoration = "manual";

estadoServicio();
acciones.actualizarAlertas();
setInterval(estadoServicio, 60000);
navegar();
