// Ficha del modelo y su evaluación en el conjunto de prueba (cifras del notebook 02).

import { api } from "../api.js";
import { curvasPerdida } from "../graficos.js";
import { bloqueError, vacio } from "../ui.js";
import { entero, esc, num } from "../util.js";

const METODOS = [
  { clave: "clasico", nombre: "Clásico, etapa 1" },
  { clave: "unet_simple", nombre: "U-Net sin post-proceso" },
  { clave: "unet", nombre: "U-Net con post-proceso (final)" },
];

export async function vistaModelo(main) {
  main.innerHTML = '<div class="pagina"><div class="esqueleto" style="height:420px"></div></div>';
  let m;
  try {
    m = await api.modelo();
  } catch (e) {
    main.innerHTML = `<div class="pagina">${bloqueError(e.message)}</div>`;
    return;
  }
  const f = m.ficha || {};
  const mp = m.metricas_prueba || {};
  const pp = m.postproceso || {};

  const filas = METODOS.filter((x) => mp[x.clave]).map((x) => {
    const r = mp[x.clave];
    const final = x.clave === "unet";
    return `<tr class="${final ? "resaltada" : ""}"><td>${esc(x.nombre)}</td>
      <td class="num">${num(r.pq, 3)}</td><td class="num">${num(r.f1, 3)}</td><td class="num">${num(r.precision, 3)}</td>
      <td class="num">${num(r.recall, 3)}</td><td class="num">${r.ap50 === null || r.ap50 === undefined ? "no aplica" : num(r.ap50, 3)}</td>
      <td class="num">${num(r.dice, 3)}</td><td class="num">${num(r.iou, 3)}</td>
      <td class="num">${entero(r.tp)} / ${entero(r.fp)} / ${entero(r.fn)}</td></tr>`;
  }).join("");

  main.innerHTML = `<div class="pagina">
    <div class="encabezado"><div><h1>Modelo</h1>
      <p>Arquitectura, entrenamiento y evaluación de la U-Net. Las métricas se calcularon una sola vez sobre imágenes con
      anotación que no se usaron para entrenar ni para elegir parámetros.</p></div></div>

    <div class="rejilla rejilla-1-2">
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Ficha</h2>${m.cargado ? '<span class="etiqueta-estado bueno">Cargado</span>' : '<span class="etiqueta-estado prioritaria">No disponible</span>'}</div>
        ${f.parametros ? `<dl class="ficha">
          <dt>Arquitectura</dt><dd>${esc(f.arquitectura)}, ${entero(f.parametros)} parámetros</dd>
          <dt>Entrada</dt><dd>1 canal, ${f.lado_entrada} x ${f.lado_entrada} px</dd>
          <dt>Normalización</dt><dd>${esc(f.normalizacion)}</dd>
          <dt>Pérdida</dt><dd>${esc(f.perdida)}</dd>
          <dt>Optimizador</dt><dd>${esc(f.optimizador)}</dd>
          <dt>Lote y recorte</dt><dd>${f.lote} recortes de ${f.lado_recorte} px</dd>
          <dt>Épocas</dt><dd>${f.epocas}; se conservó la ${f.epoca_elegida} (menor pérdida de validación)</dd>
          <dt>Datos</dt><dd>${f.imagenes_entrenamiento} de entrenamiento, ${f.imagenes_validacion} de validación</dd>
          <dt>Tiempo</dt><dd>${num(f.minutos_entrenamiento, 0)} min en CPU</dd>
          <dt>Post-proceso</dt><dd>${f.postproceso ? `umbral ${num(pp.umbral, 2)}, cierre ${pp.k_cierre} px, área mínima ${pp.area_min} px` : "pendiente de ajuste en validación"}</dd>
        </dl>` : vacio("Ficha no disponible", "La ficha se escribe al terminar el entrenamiento con scripts/entrenar.py.")}
      </section>
      <section class="tarjeta">
        <div class="tarjeta-cabecera"><h2>Curvas de aprendizaje</h2><span class="sub">BCE + Dice por época</span></div>
        <div data-curvas></div>
      </section>
    </div>

    <section class="tarjeta separado">
      <div class="tarjeta-cabecera"><h2>Evaluación en el conjunto de prueba</h2>
        <span class="sub">${mp.n_imagenes ? `${mp.n_imagenes} imágenes, ${entero(mp.n_filamentos_referencia)} filamentos anotados` : ""}</span></div>
      ${filas ? `<div class="tabla-envoltura"><table class="tabla">
        <thead><tr><th>Método</th><th class="num">PQ</th><th class="num">F1</th><th class="num">Precision</th><th class="num">Recall</th>
        <th class="num">AP@0,5</th><th class="num">Dice</th><th class="num">IoU</th><th class="num">TP / FP / FN</th></tr></thead>
        <tbody>${filas}</tbody></table></div>
        <p class="ayuda separado">PQ, Dice e IoU son medias por imagen. TP, FP y FN se suman en todas las imágenes y de ellos salen
        precision, recall y F1, como en la sesión 11: un filamento predicho es acierto si su IoU con el filamento anotado más
        parecido es de al menos 0,5 y ese filamento no fue asignado antes a otra predicción.
        AP@0,5 ordena los filamentos por la probabilidad media que les asigna la red; el método clásico no da esa puntuación.</p>`
        : vacio("Sin evaluación disponible", "Ejecuta el notebook 02 para generar resultados/etapa_2_unet/metricas_modelo.json.")}
    </section>

    <section class="tarjeta separado texto-largo" style="max-width:none">
      <h2 style="margin-bottom:8px">Cómo leer estas métricas</h2>
      <p><strong>Dice e IoU</strong> comparan la máscara completa de una imagen con la anotada, píxel por píxel. Con 0,4 % de
      píxeles de filamento, la accuracy de píxeles no sirve: marcar todo como fondo ya da 99,6 %.</p>
      <p><strong>Precision, recall y F1</strong> cuentan filamentos, no píxeles. Precision dice qué parte de lo detectado es
      correcto; recall, qué parte de lo anotado se encontró.</p>
      <p><strong>PQ</strong> (Panoptic Quality) es la métrica de la competencia: multiplica la calidad del contorno de los
      aciertos (IoU medio) por el F1. Un filamento partido en dos fragmentos cuenta como un error aunque los píxeles estén bien.</p>
      ${mp.acuerdo_anotadores ? `<p><strong>Referencia humana.</strong> En las ${mp.acuerdo_anotadores.n_imagenes} imágenes de prueba con dos o
      más anotadores, el segundo anotador comparado con el primero obtiene Dice ${num(mp.acuerdo_anotadores.dice, 3)} y
      PQ ${num(mp.acuerdo_anotadores.pq, 3)}. Dos especialistas tampoco coinciden por completo, y eso ayuda a interpretar los
      valores del modelo.</p>` : ""}
    </section></div>`;

  if (m.historial && m.historial.length) {
    curvasPerdida(main.querySelector("[data-curvas]"), m.historial);
  } else {
    main.querySelector("[data-curvas]").innerHTML = vacio("Sin historial", "El historial se genera al entrenar con scripts/entrenar.py.");
  }
}
