// Alertas generadas y configuración de las reglas que las producen.

import { api } from "../api.js";
import { aviso, bloqueError, etiquetaNivel, ICONOS, vacio } from "../ui.js";
import { esc, fechaLocal, fechaObs, num } from "../util.js";

const TIPOS = { deteccion: "Detección", seguimiento: "Seguimiento", calidad: "Calidad" };

export async function vistaAlertas(main, al) {
  const estado = { pendientes: true };
  main.innerHTML = `<div class="pagina">
    <div class="encabezado"><div><h1>Alertas</h1>
      <p>Avisos generados por reglas verificables sobre cada análisis. Sirven para priorizar la revisión de un especialista.</p></div></div>

    <section class="conceptos">
      <div class="tarjeta concepto"><h3>Detección</h3><p>Encontrar filamentos en una imagen. Es lo que hace la U-Net y lo que se evaluó con métricas.</p>
        <div class="estado-concepto"><span class="etiqueta-estado bueno">${ICONOS.bueno}Incluido</span></div></div>
      <div class="tarjeta concepto"><h3>Seguimiento</h3><p>Comparar observaciones cercanas en el tiempo para notar cambios, como una disminución marcada del área.</p>
        <div class="estado-concepto"><span class="etiqueta-estado bueno">${ICONOS.bueno}Incluido, con reglas simples</span></div></div>
      <div class="tarjeta concepto"><h3>Predicción</h3><p>Anticipar una erupción o una eyección de masa coronal. Requiere otros datos y una validación específica.</p>
        <div class="estado-concepto"><span class="etiqueta-estado">${ICONOS.informativa}No incluido</span></div></div>
    </section>

    <div class="rejilla separado" style="grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);align-items:start" data-columnas>
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Alertas generadas</h2>
          <div class="segmentado" role="group" aria-label="Filtro de alertas">
            <button type="button" data-filtro="1" aria-pressed="true">Pendientes</button>
            <button type="button" data-filtro="0" aria-pressed="false">Todas</button>
          </div></div>
        <div data-lista></div>
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Reglas</h2><span class="sub">se aplican a los análisis nuevos</span></div>
        <div data-reglas></div>
      </section>
    </div></div>`;
  if (window.matchMedia("(max-width: 1180px)").matches) main.querySelector("[data-columnas]").style.gridTemplateColumns = "minmax(0,1fr)";
  const q = (s) => main.querySelector(s);

  async function cargarAlertas() {
    q("[data-lista]").innerHTML = '<div class="esqueleto" style="height:160px"></div>';
    try {
      const lista = await api.alertas(estado.pendientes);
      if (!lista.length) {
        q("[data-lista]").innerHTML = vacio(estado.pendientes ? "No hay alertas pendientes" : "Todavía no hay alertas",
          "Cuando un análisis cumpla alguna regla activa, la alerta aparecerá aquí con el motivo.");
        return;
      }
      q("[data-lista]").innerHTML = lista.map((a) => `
        <div class="alerta ${a.revisada ? "revisada" : ""}">
          <div class="alerta-icono ${a.nivel}">${ICONOS[a.nivel] || ""}</div>
          <div class="alerta-cuerpo">
            <h3>${esc(a.titulo)} ${etiquetaNivel(a.nivel)}</h3>
            <p>${esc(a.detalle)}</p>
            <div class="alerta-meta">Análisis <a href="#/analisis/${a.analisis_id}">#${a.analisis_id}</a>, observación ${esc(fechaObs(a.fecha_obs))}.
              Generada ${esc(fechaLocal(a.creado))}.</div>
          </div>
          <div><button class="boton boton-chico" data-revisar="${a.id}" data-estado="${a.revisada ? 0 : 1}">
            ${a.revisada ? "Reabrir" : "Marcar revisada"}</button></div>
        </div>`).join("");
      main.querySelectorAll("[data-revisar]").forEach((b) => b.addEventListener("click", async () => {
        try {
          await api.marcarAlerta(Number(b.dataset.revisar), b.dataset.estado === "1");
          aviso(b.dataset.estado === "1" ? "Alerta marcada como revisada" : "Alerta reabierta");
          al.actualizarAlertas();
          cargarAlertas();
        } catch (e) {
          aviso(e.message, "error");
        }
      }));
    } catch (e) {
      q("[data-lista]").innerHTML = bloqueError(e.message);
    }
  }

  async function cargarReglas() {
    try {
      const reglas = await api.reglas();
      q("[data-reglas]").innerHTML = reglas.map((r) => `
        <form class="regla" data-regla="${r.id}">
          <label class="interruptor" title="Activar o desactivar">
            <input type="checkbox" name="activa" ${r.activa ? "checked" : ""} aria-label="Activar ${esc(r.nombre)}"><span></span>
          </label>
          <div>
            <h3>${esc(r.nombre)} <span class="etiqueta-tipo">${TIPOS[r.tipo]}</span> ${etiquetaNivel(r.nivel)}</h3>
            <p>${esc(r.descripcion)}</p>
            <div class="regla-campos">
              <div class="campo"><label>Umbral (${esc(r.unidad)})</label>
                <input class="entrada" type="number" name="valor" step="any" min="0" value="${r.valor}" required></div>
              ${r.extra !== null && r.extra !== undefined ? `<div class="campo"><label>Ventana (${esc(r.extra_unidad || "")})</label>
                <input class="entrada" type="number" name="extra" step="any" min="0" value="${r.extra}"></div>` : ""}
              <button class="boton boton-chico" type="submit">Guardar</button>
              <button class="boton boton-chico" type="button" data-defecto="${r.valor_defecto}">Valor por defecto (${num(r.valor_defecto, r.valor_defecto % 1 ? 1 : 0)})</button>
            </div>
          </div>
        </form>`).join("");
      main.querySelectorAll("[data-regla]").forEach((f) => {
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
      });
    } catch (e) {
      q("[data-reglas]").innerHTML = bloqueError(e.message);
    }
  }

  main.querySelectorAll("[data-filtro]").forEach((b) => b.addEventListener("click", () => {
    estado.pendientes = b.dataset.filtro === "1";
    main.querySelectorAll("[data-filtro]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    cargarAlertas();
  }));
  await Promise.all([cargarAlertas(), cargarReglas()]);
}
