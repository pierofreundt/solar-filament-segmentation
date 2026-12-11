// Qué hacer con cada alerta y para qué sirve la plataforma dentro de la cadena de respuesta
// del clima espacial. Filum detecta y sigue filamentos; la confirmación de una erupción y el
// pronóstico de su impacto en la Tierra corresponden a los centros oficiales.

import { esc } from "./util.js";

export const ENLACES = {
  swpc: { texto: "NOAA SWPC", url: "https://www.swpc.noaa.gov" },
  esa: { texto: "Servicio de Clima Espacial de la ESA", url: "https://swe.ssa.esa.int" },
  sdo: { texto: "SDO (ultravioleta extremo)", url: "https://sdo.gsfc.nasa.gov/data/" },
  soho: { texto: "SOHO LASCO (coronógrafo)", url: "https://soho.nascom.nasa.gov/data/realtime-images.html" },
};

// Cuatro pasos: lo que hace Filum, lo que hace un observador y lo que hacen los centros oficiales
export const CADENA = [
  {
    titulo: "Filum detecta y avisa",
    texto: "En cada imagen H-alfa analizada mide área y largo de los filamentos y aplica las reglas. "
      + "Si el área baja mucho entre dos observaciones cercanas, genera una alerta prioritaria.",
    quien: "La plataforma, en segundos por imagen",
  },
  {
    titulo: "Un observador revisa",
    texto: "Mira la imagen y la superposición para descartar nubes, mala calidad o un falso positivo, "
      + "y analiza una observación cercana de otra estación GONG.",
    quien: "Persona a cargo del monitoreo",
  },
  {
    titulo: "Se confirma con otros instrumentos",
    texto: "Una erupción se confirma en imágenes de ultravioleta extremo (SDO) y en coronógrafos "
      + "(SOHO LASCO), que muestran si salió una eyección de masa coronal y hacia dónde.",
    quien: "Observador, con datos públicos",
  },
  {
    titulo: "Los centros oficiales pronostican",
    texto: "Si la eyección va hacia la Tierra, centros como NOAA SWPC o el servicio de la ESA emiten "
      + "avisos de tormenta geomagnética. Suele tardar en llegar de uno a cuatro días.",
    quien: "Operadores de satélites, redes eléctricas y GNSS actúan con esos avisos",
  },
];

// Preguntas frecuentes sobre el uso: respuestas cortas y sin exagerar lo que hace el sistema
export const PREGUNTAS_USO = [
  {
    pregunta: "¿Para qué sirve Filum?",
    respuestas: [
      "Para vigilar los filamentos sin revisar cada imagen a mano: dice cuándo hay filamentos grandes y avisa cuando "
        + "el área baja de golpe, para que un observador mire a tiempo la imagen correcta.",
      "También deja un historial con área y largo de cada filamento, útil para estudiar su evolución.",
    ],
  },
  {
    pregunta: "¿Hay que mover satélites cuando aparece una alerta?",
    respuestas: [
      "No. Una alerta de Filum no basta para eso: puede ser una nube o un error del modelo. Las decisiones "
        + "operativas se toman con los avisos oficiales de tormenta geomagnética.",
      "Con esos avisos, los operadores pueden posponer maniobras o lanzamientos, pasar equipos a modo seguro y "
        + "recalcular órbitas bajas; las empresas eléctricas y los usuarios de GNSS y radio HF se preparan.",
    ],
  },
  {
    pregunta: "¿A quién se avisa?",
    respuestas: [
      "Dentro de la organización, a la persona responsable del monitoreo solar, que confirma o descarta la alerta. "
        + "Si confirma una erupción, el seguimiento se hace con los avisos de NOAA SWPC o del servicio de la ESA.",
    ],
  },
  {
    pregunta: "¿Qué no hace?",
    respuestas: [
      "No predice erupciones ni calcula si una eyección llegará a la Tierra. Para eso hacen falta otros datos "
        + "(campo magnético, coronógrafos, viento solar) y una validación que este proyecto no hizo.",
    ],
  },
];

// Para cada regla: qué significa la alerta y los pasos a seguir
export const PROTOCOLO = {
  area_alta: {
    significa: "El área cubierta por filamentos supera el umbral de la regla. Con el valor por defecto, "
      + "es más área que en el 95 % de las imágenes de entrenamiento.",
    pasos: [
      "Revisar la superposición del análisis: descartar manchas o bordes marcados por error.",
      "Si los filamentos son reales, analizar las próximas observaciones GONG para seguir su evolución.",
      "Marcar la alerta como revisada y anotar el resultado.",
    ],
  },
  filamento_largo: {
    significa: "Algún filamento supera el largo de la regla; con el valor por defecto, es más largo que el "
      + "95 % de los anotados. Los grandes son los que más se siguen, porque si erupcionan pueden liberar "
      + "una eyección de masa coronal.",
    pasos: [
      "Confirmar en la imagen que es un solo filamento y no dos unidos.",
      "Analizar la siguiente observación GONG en una o dos horas; si el área total baja mucho, se activará la alerta de disminución.",
      "Marcar la alerta como revisada.",
    ],
  },
  disminucion_area: {
    significa: "El área de filamentos bajó mucho respecto de la observación anterior. Puede ser una erupción, "
      + "pero también nubes o una imagen de peor calidad.",
    pasos: [
      "Revisar si el mismo análisis tiene alerta de calidad y mirar la imagen: descartar nubes.",
      "Analizar una imagen de la misma hora tomada por otra estación GONG.",
      "Si el filamento desapareció de verdad, buscar la erupción en SDO y una eyección en SOHO LASCO.",
      "Si hay eyección, seguir los avisos de NOAA SWPC o de la ESA y avisar al responsable del monitoreo.",
      "Registrar lo que se encontró y marcar la alerta como revisada.",
    ],
  },
  calidad_baja: {
    significa: "No se ve el disco solar completo o hay muchos píxeles saturados: el resultado del modelo es poco confiable.",
    pasos: [
      "No usar este análisis para decidir nada.",
      "Buscar una observación cercana en el tiempo, de otra estación GONG, y analizarla.",
    ],
  },
  presencia: {
    significa: "Solo registra que la imagen tiene filamentos; casi todas los tienen.",
    pasos: ["No requiere acción."],
  },
};

// Desplegable "Qué hacer" de una regla (lo usan la vista de Alertas y el detalle de un análisis).
// Devuelve texto vacío si la regla no tiene protocolo. abierto=true lo muestra ya desplegado.
export function queHacer(reglaId, abierto = false) {
  const p = PROTOCOLO[reglaId];
  if (!p) return "";
  let pasos = "";
  for (const paso of p.pasos) pasos += `<li>${esc(paso)}</li>`;
  return `<details class="protocolo" ${abierto ? "open" : ""}><summary>Qué hacer</summary>
    <p>${esc(p.significa)}</p><ol>${pasos}</ol></details>`;
}

// Guía de la pantalla Alertas: qué significa cada nivel y qué hace cada botón
export const NIVELES = [
  { nivel: "informativa", texto: "Solo deja registro. No pide ninguna acción." },
  { nivel: "atencion", texto: "Algo fuera de lo común en una imagen. Conviene revisarla, sin urgencia." },
  { nivel: "prioritaria", texto: "Cambio brusco entre dos observaciones: puede ser una erupción o una nube. "
    + "Se revisa cuanto antes y se avisa al equipo." },
];

export const ACCIONES = [
  { nombre: "Mandar alerta al equipo", texto: "Mensaje corto al canal del equipo de guardia, para que alguien mire la imagen." },
  { nombre: "Escribir correo", texto: "Correo al responsable del monitoreo con el detalle de la alerta y los pasos a seguir." },
  { nombre: "Ver imagen", texto: "Abre el análisis con los filamentos detectados para revisarlos." },
  { nombre: "Marcar revisada", texto: "La alerta deja de estar pendiente y queda en el historial." },
  { nombre: "Qué hacer", texto: "Los pasos a seguir para esa alerta." },
];

// Imagen de ejemplo para ver una alerta cuando todavía no hay ninguna (botón de la pestaña Alertas).
// Barrido del 11/12 con la U-Net y las reglas por defecto: 4 de las 100 imágenes de Prueba con anotación
// generan alerta. Se eligió la del margen más claro: su filamento más largo mide 400,6 Mm y el umbral de
// "Filamento extenso" es 270 Mm, así que genera una sola alerta, de nivel Atención.
export const EJEMPLO_ALERTA = { fuente: "referencia", nombre: "20130219063134Lh.jpeg", metodo: "unet" };

// Destinatarios de ejemplo de las notificaciones simuladas. example.org es un dominio reservado
// para ejemplos: nunca pertenece a nadie. Se pueden cambiar en el formulario antes de enviar.
export const CONTACTOS = {
  correo: "monitoreo.solar@example.org",
  mensaje: "#monitoreo-solar",
};

// Borradores del correo y del mensaje corto. "datos" trae la alerta ya en texto:
// titulo, nivel, detalle, regla, analisisId, observacion y enlace (dirección del análisis en Filum).
export function redactarCorreo(datos) {
  const asunto = `Filum: alerta ${datos.nivel.toLowerCase()}, ${datos.titulo.toLowerCase()}`;
  let mensaje = "Filum generó una alerta.\n\n"
    + `Alerta: ${datos.titulo} (${datos.nivel})\n`
    + `Detalle: ${datos.detalle}\n`
    + `Análisis: #${datos.analisisId}, observación ${datos.observacion}\n`
    + `Imagen: ${datos.enlace}\n`;
  const p = PROTOCOLO[datos.regla];
  if (p) {
    mensaje += `\nQué significa: ${p.significa}\n\nPasos a seguir:\n`;
    for (let i = 0; i < p.pasos.length; i++) {
      mensaje += `${i + 1}. ${p.pasos[i]}\n`;
    }
  }
  mensaje += "\nFilum detecta y sigue filamentos; no predice erupciones. La alerta necesita la revisión de una persona.";
  return { asunto, mensaje };
}

export function redactarMensaje(datos) {
  return `Filum, alerta ${datos.nivel.toLowerCase()}: ${datos.titulo}. ${datos.detalle} `
    + `Análisis #${datos.analisisId}, ${datos.enlace}`;
}
