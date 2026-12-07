// Presentación institucional: para qué sirve la plataforma, cómo está hecha y sus límites.

const DIAGRAMA = `<svg viewBox="0 0 760 250" role="img" aria-label="Arquitectura de Filum">
  <defs><marker id="punta" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
    <path d="M0 0L10 5L0 10z" fill="#9aa5b8"/></marker></defs>
  <g class="caja"><rect x="10" y="20" width="150" height="58" rx="8"/><text x="85" y="44" text-anchor="middle">Navegador</text>
    <text x="85" y="62" text-anchor="middle" class="sec">HTML, CSS y JavaScript</text></g>
  <g class="caja"><rect x="215" y="20" width="150" height="58" rx="8"/><text x="290" y="44" text-anchor="middle">nginx</text>
    <text x="290" y="62" text-anchor="middle" class="sec">interfaz y proxy /api</text></g>
  <g class="caja principal"><rect x="420" y="20" width="160" height="58" rx="8"/><text x="500" y="44" text-anchor="middle">API FastAPI</text>
    <text x="500" y="62" text-anchor="middle" class="sec">validación y rutas</text></g>
  <g class="caja principal"><rect x="420" y="150" width="160" height="58" rx="8"/><text x="500" y="174" text-anchor="middle">Inferencia</text>
    <text x="500" y="192" text-anchor="middle" class="sec">U-Net en PyTorch, CPU</text></g>
  <g class="caja"><rect x="620" y="20" width="130" height="58" rx="8"/><text x="685" y="44" text-anchor="middle">SQLite y archivos</text>
    <text x="685" y="62" text-anchor="middle" class="sec">historial y alertas</text></g>
  <g class="caja"><rect x="620" y="150" width="130" height="58" rx="8"/><text x="685" y="174" text-anchor="middle">Archivo GONG</text>
    <text x="685" y="192" text-anchor="middle" class="sec">NSO, en línea</text></g>
  <g class="caja"><rect x="215" y="150" width="150" height="58" rx="8"/><text x="290" y="174" text-anchor="middle">MAGFiLO local</text>
    <text x="290" y="192" text-anchor="middle" class="sec">prueba y demostración</text></g>
  <path class="flecha" d="M160 49H213"/><path class="flecha" d="M365 49H418"/><path class="flecha" d="M580 49H618"/>
  <path class="flecha" d="M500 78V148"/><path class="flecha" d="M560 78L655 148"/><path class="flecha" d="M440 78L325 148"/>
</svg>`;

export function vistaInstitucional(main) {
  main.innerHTML = `<div class="pagina">
    <div class="encabezado"><div><h1>Institucional</h1>
      <p>Qué problema resuelve Filum, cómo puede usarse en una institución y qué limitaciones tiene hoy.</p></div></div>

    <div class="rejilla rejilla-2">
      <section class="tarjeta texto-largo"><h2>Problema que resuelve</h2>
        <p class="separado">Los filamentos solares son nubes de plasma frío sostenidas por el campo magnético sobre la cromosfera. En
        imágenes H-alfa aparecen como estructuras oscuras y alargadas. Cuando un filamento se vuelve inestable puede erupcionar y
        acompañar a una eyección de masa coronal, que al llegar a la Tierra afecta satélites, comunicaciones y redes eléctricas.</p>
        <p>Hoy el marcado de filamentos es manual y lento. La red GONG produce una imagen por minuto en cada una de sus seis
        estaciones; ninguna persona puede revisarlas todas. Filum detecta los filamentos de forma automática, guarda cada resultado
        y avisa cuando una regla verificable indica que conviene revisar una observación.</p></section>
      <section class="tarjeta texto-largo"><h2>Aplicaciones y beneficios</h2>
        <ul class="separado">
          <li>Catálogos de filamentos con fecha, área y largo, útiles para estudios estadísticos del ciclo solar.</li>
          <li>Monitoreo de observaciones recientes del archivo GONG, con historial consultable.</li>
          <li>Apoyo a centros de clima espacial: priorizar qué imágenes revisar, no reemplazar al especialista.</li>
          <li>Docencia: comparar el método clásico con la red y ver sus errores frente a una anotación experta.</li>
          <li>Trazabilidad: cada análisis guarda imagen, parámetros, versión del método, métricas y reporte.</li>
        </ul></section>
    </div>

    <section class="tarjeta separado diagrama"><div class="tarjeta-cabecera"><h2>Arquitectura</h2>
      <span class="sub">dos contenedores Docker, sin GPU</span></div>${DIAGRAMA}
      <p class="ayuda separado">El navegador habla solo con nginx. nginx entrega la interfaz y reenvía las rutas /api al backend. El
      backend valida cada petición, obtiene la imagen (archivo local, subida o GONG), ejecuta el modelo, guarda el resultado y evalúa
      las reglas de alerta. La documentación interactiva de la API está en /api/docs.</p></section>

    <div class="rejilla rejilla-3 separado">
      <section class="tarjeta texto-largo"><h2>Infraestructura</h2>
        <ul class="separado"><li>Medido en una laptop con Intel Core i7 de 4 núcleos, sin GPU: unos 2 s por imagen, o 3 s si se descarga de GONG. Con la CPU ocupada por otros programas tarda más: de 7 a 14 s en la prueba con Docker.</li>
        <li>El backend ocupa cerca de 1 GB de RAM con el modelo cargado.</li>
        <li>Disco: 1,7 GB la imagen Docker del backend, que incluye PyTorch y el modelo, y 0,1 GB la de la interfaz, más el almacén de análisis.</li>
        <li>Conexión a internet solo para consultar GONG; el resto funciona sin conexión.</li>
        <li>El código usa solo la CPU; con una GPU la inferencia sería más rápida, pero habría que indicar el dispositivo al cargar el modelo.</li></ul></section>
      <section class="tarjeta texto-largo"><h2>Integraciones y escalabilidad</h2>
        <ul class="separado"><li>API REST documentada: otros sistemas pueden pedir análisis y leer resultados en JSON o CSV.</li>
        <li>Una tarea programada puede analizar cada hora la última imagen de GONG.</li>
        <li>Para varios usuarios: PostgreSQL en lugar de SQLite y varias réplicas del backend.</li>
        <li>Nuevas fuentes H-alfa (por ejemplo, otros observatorios) se agregan en un solo módulo.</li></ul></section>
      <section class="tarjeta texto-largo"><h2>Limitaciones actuales</h2>
        <ul class="separado"><li>El modelo no predice erupciones; solo detecta filamentos.</li>
        <li>Entrenado con imágenes GONG de 2011 a 2022; otros telescopios pueden requerir ajuste.</li>
        <li>Se pierde la mayoría de los filamentos pequeños y de los poco contrastados, y el 5 % de los filamentos anotados queda partido en dos o más detecciones.</li>
        <li>La puntuación de la red no es una probabilidad calibrada.</li>
        <li>No hay usuarios ni permisos: pensado para una red interna.</li></ul></section>
    </div>

    <section class="tarjeta separado texto-largo" style="max-width:none"><h2>Evolución futura</h2>
      <p class="separado">Seguimiento de cada filamento entre observaciones con un identificador, como en el seguimiento de objetos en
      video; clasificación de la quiralidad que trae la anotación de MAGFiLO; calibración de la puntuación de la red; autenticación
      de usuarios; y un estudio, con datos de eyecciones de masa coronal, de si la desaparición de filamentos detectada por la
      plataforma anticipa eventos. Esto último sería un trabajo de predicción distinto, que requiere su propia validación.</p>
    </section></div>`;
}
