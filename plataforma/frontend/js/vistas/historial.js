// Historial de análisis, detalle de un análisis y comparación de dos análisis.

import { api } from "../api.js";
import { aviso, bloqueError, confirmar, htmlResultado, ICONOS, NOMBRE_FUENTE, NOMBRE_METODO, opcionesVisor, vacio } from "../ui.js";
import { entero, esc, fechaLocal, fechaObs, num, porcentaje } from "../util.js";
import { crearVisor } from "../visor.js";

const POR_PAGINA = 25;

export async function vistaHistorial(main, al) {
  const estado = { fuente: "", metodo: "", pagina: 0, seleccion: new Set() };
  main.innerHTML = `<div class="pagina">
    <div class="encabezado"><div><h1>Historial</h1><p>Todos los análisis guardados, con sus parámetros, resultados y reportes.</p></div>
      <div class="encabezado-acciones">
        <button class="boton" data-comparar disabled>Comparar selección</button>
        <a class="boton" href="${api.csvHistorial()}">${ICONOS.descargar}Exportar CSV</a>
      </div></div>
    <section class="tarjeta">
      <div class="encabezado-acciones" style="margin-bottom:14px">
        <select class="entrada" data-filtro-fuente aria-label="Filtrar por fuente">
          <option value="">Todas las fuentes</option>
          ${Object.entries(NOMBRE_FUENTE).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}
        </select>
        <select class="entrada" data-filtro-metodo aria-label="Filtrar por método">
          <option value="">Todos los métodos</option><option value="unet">U-Net</option><option value="clasico">Clásico (etapa 1)</option>
        </select>
        <span class="ayuda" style="align-self:center">Marca dos análisis para compararlos.</span>
      </div>
      <div data-tabla></div>
      <div class="encabezado-acciones separado" data-paginas></div>
    </section></div>`;
  const q = (s) => main.querySelector(s);

  async function cargar() {
    q("[data-tabla]").innerHTML = '<div class="esqueleto" style="height:220px"></div>';
    let datos;
    try {
      datos = await api.historial({ limite: POR_PAGINA, desplazamiento: estado.pagina * POR_PAGINA, fuente: estado.fuente, metodo: estado.metodo });
    } catch (e) {
      q("[data-tabla]").innerHTML = bloqueError(e.message);
      return;
    }
    if (!datos.total) {
      q("[data-tabla]").innerHTML = vacio("Sin análisis guardados", "Cada análisis que hagas queda registrado aquí con su imagen, parámetros y resultados.",
        '<a class="boton boton-chico" href="#/analizar">Hacer un análisis</a>');
      q("[data-paginas]").innerHTML = "";
      return;
    }
    q("[data-tabla]").innerHTML = `<div class="tabla-envoltura"><table class="tabla">
      <thead><tr><th class="min"><span class="ayuda">Sel.</span></th><th class="min"></th><th>Análisis</th><th>Observación</th><th>Fuente</th>
      <th>Método</th><th class="num">Filamentos</th><th class="num">Área</th><th class="num">PQ</th><th class="num">Alertas</th><th class="min"></th></tr></thead>
      <tbody>${datos.analisis.map((a) => `
        <tr class="${estado.seleccion.has(a.id) ? "resaltada" : ""}">
          <td><input type="checkbox" data-sel="${a.id}" ${estado.seleccion.has(a.id) ? "checked" : ""} aria-label="Seleccionar análisis ${a.id}"></td>
          <td><img class="miniatura-tabla" src="${api.archivo(a.id, "miniatura.jpg")}" alt="" loading="lazy"></td>
          <td><a href="#/analisis/${a.id}">#${a.id}</a><div class="ayuda">${esc(fechaLocal(a.creado))}</div></td>
          <td>${esc(fechaObs(a.fecha_obs))}<div class="ayuda">${esc(a.sitio && a.sitio !== "Desconocido" ? a.sitio : (a.nombre_original || a.nombre))}</div></td>
          <td>${esc(NOMBRE_FUENTE[a.fuente] || a.fuente)}</td>
          <td>${esc(NOMBRE_METODO[a.metodo])}</td>
          <td class="num">${entero(a.n_filamentos)}</td>
          <td class="num">${porcentaje(a.area_pct_disco)}</td>
          <td class="num">${a.metricas_ref ? num(a.metricas_ref.pq, 3) : '<span class="ayuda">sin ref.</span>'}</td>
          <td class="num">${a.n_alertas || ""}</td>
          <td><div class="encabezado-acciones" style="flex-wrap:nowrap">
            <a class="boton boton-chico" href="${api.reporte(a.id)}" target="_blank" rel="noopener" title="Reporte">${ICONOS.documento}</a>
            <button class="boton boton-chico" data-borrar="${a.id}" title="Eliminar" aria-label="Eliminar análisis ${a.id}">${ICONOS.basura}</button>
          </div></td>
        </tr>`).join("")}</tbody></table></div>`;

    const paginas = Math.ceil(datos.total / POR_PAGINA);
    q("[data-paginas]").innerHTML = paginas > 1 ? `
      <button class="boton boton-chico" data-pag="-1" ${estado.pagina === 0 ? "disabled" : ""}>Anterior</button>
      <span class="ayuda" style="align-self:center">Página ${estado.pagina + 1} de ${paginas}, ${datos.total} análisis</span>
      <button class="boton boton-chico" data-pag="1" ${estado.pagina >= paginas - 1 ? "disabled" : ""}>Siguiente</button>`
      : `<span class="ayuda">${datos.total} análisis</span>`;
    q("[data-paginas]").querySelectorAll("[data-pag]").forEach((b) => b.addEventListener("click", () => { estado.pagina += Number(b.dataset.pag); cargar(); }));

    main.querySelectorAll("[data-sel]").forEach((c) => c.addEventListener("change", () => {
      const id = Number(c.dataset.sel);
      if (c.checked) estado.seleccion.add(id); else estado.seleccion.delete(id);
      if (estado.seleccion.size > 2) {
        const primero = estado.seleccion.values().next().value;
        estado.seleccion.delete(primero);
        aviso("Se comparan dos análisis a la vez; se quitó el primero seleccionado");
        cargar();
      }
      c.closest("tr").classList.toggle("resaltada", c.checked);
      q("[data-comparar]").disabled = estado.seleccion.size !== 2;
    }));

    main.querySelectorAll("[data-borrar]").forEach((b) => b.addEventListener("click", async () => {
      const id = Number(b.dataset.borrar);
      const ok = await confirmar(`¿Eliminar el análisis #${id}?`, "Se borran sus imágenes, filamentos y alertas. Esta acción no se puede deshacer.");
      if (!ok) return;
      try {
        await api.eliminar(id);
        estado.seleccion.delete(id);
        aviso(`Análisis #${id} eliminado`);
        al.actualizarAlertas();
        cargar();
      } catch (e) {
        aviso(e.message, "error");
      }
    }));
  }

  q("[data-filtro-fuente]").addEventListener("change", (ev) => { estado.fuente = ev.target.value; estado.pagina = 0; cargar(); });
  q("[data-filtro-metodo]").addEventListener("change", (ev) => { estado.metodo = ev.target.value; estado.pagina = 0; cargar(); });
  q("[data-comparar]").addEventListener("click", () => {
    const [a, b] = [...estado.seleccion].sort((x, y) => x - y);
    location.hash = `#/comparar/${a}/${b}`;
  });
  await cargar();
}

export async function vistaDetalle(main, al, id) {
  main.innerHTML = '<div class="pagina"><div class="esqueleto" style="height:420px"></div></div>';
  let a;
  try {
    a = await api.analisis(id);
  } catch (e) {
    main.innerHTML = `<div class="pagina">${vacio("Análisis no encontrado", e.message, '<a class="boton boton-chico" href="#/historial">Volver al historial</a>')}</div>`;
    return;
  }
  main.innerHTML = `<div class="pagina">
    <div class="encabezado"><div><h1>Análisis #${a.id}</h1>
      <p>${esc(NOMBRE_FUENTE[a.fuente])}, ${esc(NOMBRE_METODO[a.metodo])}. Procedencia: ${esc(a.procedencia || "no indicada")}.
      ${a.url ? `<a href="${esc(a.url)}" target="_blank" rel="noopener">Archivo original</a>` : ""}</p></div>
      <div class="encabezado-acciones"><a class="boton" href="#/historial">Volver</a>
      <button class="boton" data-borrar>${ICONOS.basura}Eliminar</button></div></div>
    <div class="rejilla" style="grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);align-items:start" data-detalle>
      <section class="tarjeta visor-tarjeta" data-visor></section>
      <div class="resultado" style="margin-top:0">${htmlResultado(a)}</div>
    </div></div>`;
  if (window.matchMedia("(max-width: 1180px)").matches) main.querySelector("[data-detalle]").style.gridTemplateColumns = "minmax(0,1fr)";
  const visor = crearVisor(main.querySelector("[data-visor]"));
  await visor.mostrarResultado(opcionesVisor(a));
  main.querySelector("[data-borrar]").addEventListener("click", async () => {
    if (!(await confirmar(`¿Eliminar el análisis #${a.id}?`, "Se borran sus imágenes, filamentos y alertas."))) return;
    try {
      await api.eliminar(a.id);
      aviso(`Análisis #${a.id} eliminado`);
      al.actualizarAlertas();
      location.hash = "#/historial";
    } catch (e) {
      aviso(e.message, "error");
    }
  });
}

export async function vistaComparar(main, _al, idA, idB) {
  main.innerHTML = '<div class="pagina"><div class="esqueleto" style="height:420px"></div></div>';
  let a;
  let b;
  try {
    [a, b] = await Promise.all([api.analisis(idA), api.analisis(idB)]);
  } catch (e) {
    main.innerHTML = `<div class="pagina">${bloqueError(e.message)}</div>`;
    return;
  }
  const fila = (etiqueta, va, vb, formato, invertir = false) => {
    let dif = "";
    if (typeof va === "number" && typeof vb === "number") {
      const d = vb - va;
      dif = `${d > 0 ? "+" : ""}${formato(d)}`;
    }
    return `<tr><td>${esc(etiqueta)}</td><td class="num">${va === null || va === undefined ? "" : formato(va)}</td>
      <td class="num">${vb === null || vb === undefined ? "" : formato(vb)}</td><td class="num">${invertir ? "" : dif}</td></tr>`;
  };
  const n0 = (v) => entero(v);
  const n2 = (v) => num(v, 2);
  const n3 = (v) => num(v, 3);
  let filasRef = "";
  if (a.metricas_ref && b.metricas_ref) {
    filasRef = fila("Dice frente a la referencia", a.metricas_ref.dice, b.metricas_ref.dice, n3) +
      fila("F1 de filamentos", a.metricas_ref.f1, b.metricas_ref.f1, n3) + fila("PQ", a.metricas_ref.pq, b.metricas_ref.pq, n3);
  }
  main.innerHTML = `<div class="pagina">
    <div class="encabezado"><div><h1>Comparar análisis #${a.id} y #${b.id}</h1>
      <p>${a.nombre === b.nombre ? "Misma imagen con distinto método o parámetros." : "Dos observaciones distintas."}</p></div>
      <div class="encabezado-acciones"><a class="boton" href="#/historial">Volver</a></div></div>
    <div class="rejilla rejilla-2">
      <section class="tarjeta visor-tarjeta" data-visor-a></section>
      <section class="tarjeta visor-tarjeta" data-visor-b></section>
    </div>
    <section class="tarjeta separado"><div class="tabla-envoltura"><table class="tabla">
      <thead><tr><th></th><th class="num">#${a.id}</th><th class="num">#${b.id}</th><th class="num">Diferencia</th></tr></thead>
      <tbody>
        ${fila("Observación", fechaObs(a.fecha_obs), fechaObs(b.fecha_obs), (v) => esc(v), true)}
        ${fila("Método", NOMBRE_METODO[a.metodo], NOMBRE_METODO[b.metodo], (v) => esc(v), true)}
        ${fila("Filamentos detectados", a.n_filamentos, b.n_filamentos, n0)}
        ${fila("Área filamentaria (% del disco)", a.area_pct_disco, b.area_pct_disco, n2)}
        ${fila("Filamento más largo (Mm)", a.largo_max_mm, b.largo_max_mm, n0)}
        ${filasRef}
      </tbody></table></div></section></div>`;
  const va = crearVisor(main.querySelector("[data-visor-a]"));
  const vb = crearVisor(main.querySelector("[data-visor-b]"));
  await Promise.all([va.mostrarResultado(opcionesVisor(a)), vb.mostrarResultado(opcionesVisor(b))]);
}
