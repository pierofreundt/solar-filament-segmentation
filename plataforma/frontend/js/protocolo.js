// Textos de la sección Alertas: para qué sirve la plataforma dentro de la cadena de respuesta del clima
// espacial, la guía de la pantalla, el caso real y los borradores de los avisos. Qué hacer con cada alerta
// (acción, recursos, escalamiento, escenarios) lo arma la API en backend/app/recomendaciones.py.
// Filum detecta y sigue filamentos; la confirmación de una erupción y el pronóstico de su impacto en la
// Tierra corresponden a los centros oficiales.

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
      + "Si un filamento extenso desaparece o el área baja mucho entre dos observaciones cercanas, genera una "
      + "alerta prioritaria con su ficha de decisión.",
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
        + "uno desaparece o el área baja de golpe, para que un observador mire a tiempo la imagen correcta.",
      "Cada alerta trae una ficha de decisión: qué conviene hacer y en qué plazo, con qué instrumentos se confirma, "
        + "quién decide en cada nivel y con qué datos se sostiene la recomendación.",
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

// Guía de la pantalla Alertas: qué significa cada nivel y qué hace cada botón
export const NIVELES = [
  { nivel: "informativa", texto: "Solo deja registro. No pide ninguna acción." },
  { nivel: "atencion", texto: "Algo fuera de lo común en una imagen. Conviene revisarla, sin urgencia." },
  { nivel: "prioritaria", texto: "Cambio brusco entre dos observaciones: puede ser una erupción o una nube. "
    + "Se revisa en la próxima hora y se avisa al equipo." },
];

export const ACCIONES = [
  { nombre: "Ver recomendación", texto: "La ficha de decisión: acción y plazo, recursos, escalamiento, escenarios y evidencia." },
  { nombre: "Mandar alerta al equipo", texto: "Mensaje corto al canal del equipo de guardia, para que alguien mire la imagen." },
  { nombre: "Escribir correo", texto: "Correo al responsable del monitoreo con la situación, la acción recomendada y los pasos." },
  { nombre: "Ver imagen", texto: "Abre el análisis con los filamentos detectados para revisarlos." },
  { nombre: "Marcar revisada", texto: "La alerta deja de estar pendiente y queda en el historial." },
];

// Caso real para ver una alerta prioritaria: la erupción del 29 de septiembre de 2013. Los datos del evento
// salen de las fuentes citadas; las medidas de Filum salen de analizar las dos observaciones GONG de Big Bear
// (la letra B del nombre), tomadas antes y después de la erupción. Necesita conexión a internet.
export const CASO_REAL = {
  titulo: "Caso real: erupción del 29 de septiembre de 2013",
  parrafos: [
    "El 29 de septiembre de 2013 erupcionó un filamento grande del hemisferio norte del Sol. El catálogo de "
      + "eyecciones en halo de SOHO LASCO registra la erupción a las 21:12 UTC, cerca de N23 W25, y una eyección "
      + "de masa coronal de unos 1000 km/s. La eyección llegó a la Tierra el 2 de octubre (choque a las 01:20 UTC "
      + "según el registro del CCMC de la NASA) y causó una tormenta geomagnética con Kp máximo 6 y auroras.",
    "Filum analiza dos observaciones H-alfa de la estación GONG de Big Bear, de las 20:30 y las 21:30 UTC. El "
      + "filamento más largo pasa de unos 417 Mm a 177 Mm y se genera la alerta prioritaria Desaparición de un "
      + "filamento extenso. La regla de disminución del área no se activa: el área total baja 47 %, menos que su "
      + "umbral de 50 %.",
  ],
  fuentes: [
    { texto: "SOHO LASCO, eyección en halo del 29/09/2013", url: "https://umbra.nascom.nasa.gov/lasco/observations/halo/2013/130929" },
    { texto: "NASA CCMC, llegada a la Tierra", url: "https://webtools.ccmc.gsfc.nasa.gov/CMEscoreboard/prediction/detail/98" },
    { texto: "NASA, la erupción vista por SDO", url: "https://www.nasa.gov/content/solar-filament-eruption-creates-canyon-of-fire" },
    { texto: "NASA, auroras del 2 de octubre", url: "https://www.nasa.gov/image-article/aurora-new-york-oct-2-2013" },
  ],
  // En este orden: primero la observación anterior, para que la segunda tenga con qué compararse
  observaciones: [
    { fuente: "gong", nombre: "20130929203054Bh.jpg", metodo: "unet" },
    { fuente: "gong", nombre: "20130929213054Bh.jpg", metodo: "unet" },
  ],
};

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

// Borradores del correo y del mensaje corto.
// "datos" trae la alerta ya en texto: titulo, nivel, detalle, analisisId, observacion, enlace (dirección del
// análisis en Filum) y enlaceFicha (dirección de la ficha de decisión).
// "ficha" es la ficha de decisión que devuelve la API: de ahí salen prioridad, acción, pasos y escalamiento.
export function redactarCorreo(datos, ficha) {
  const asunto = `Filum: alerta ${datos.nivel.toLowerCase()} ${ficha.prioridad.codigo}, ${datos.titulo.toLowerCase()}`;
  // niveles es una lista que empieza en 0 y los niveles empiezan en 1: por eso el "- 1"
  const nivel = ficha.escalamiento.niveles[ficha.escalamiento.nivel_actual - 1];
  let mensaje = "Filum generó una alerta.\n\n"
    + `Alerta: ${datos.titulo} (${datos.nivel})\n`
    + `Prioridad: ${ficha.prioridad.codigo}, ${ficha.prioridad.plazo.toLowerCase()}\n`
    + `Situación: ${datos.detalle}\n`
    + `Análisis: #${datos.analisisId}, observación ${datos.observacion}\n`
    + `Imagen: ${datos.enlace}\n`
    + `Ficha de decisión: ${datos.enlaceFicha}\n\n`
    + `Acción recomendada: ${ficha.accion.titulo}.\n${ficha.accion.justificacion}\n\nPasos a seguir:\n`;
  for (let i = 0; i < ficha.accion.pasos.length; i++) {
    mensaje += `${i + 1}. ${ficha.accion.pasos[i]}\n`;
  }
  mensaje += `\nEscalamiento: nivel ${nivel.nivel}, ${nivel.quien}. ${ficha.escalamiento.condicion}\n`
    + "\nFilum detecta y sigue filamentos; no predice erupciones. La alerta necesita la revisión de una persona.";
  return { asunto, mensaje };
}

export function redactarMensaje(datos, ficha) {
  return `Filum, alerta ${datos.nivel.toLowerCase()} ${ficha.prioridad.codigo}: ${datos.titulo}. ${datos.detalle} `
    + `Acción: ${ficha.accion.titulo.toLowerCase()}. Ficha: ${datos.enlaceFicha}`;
}
