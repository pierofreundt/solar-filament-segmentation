// Cliente de la API. Todas las rutas son relativas: el frontend y la API
// comparten origen (el backend en local, o nginx como proxy en Docker).

const BASE = "api";

export class ErrorApi extends Error {
  constructor(mensaje, estado, campos) {
    super(mensaje);
    this.estado = estado;
    this.campos = campos || [];
  }
}

async function pedir(ruta, opciones = {}) {
  let respuesta;
  try {
    respuesta = await fetch(`${BASE}${ruta}`, opciones);
  } catch {
    throw new ErrorApi("No hay conexión con el servidor de Filum.", 0);
  }
  if (respuesta.status === 204) return null;
  const tipo = respuesta.headers.get("content-type") || "";
  const cuerpo = tipo.includes("application/json") ? await respuesta.json() : await respuesta.text();
  if (!respuesta.ok) {
    const mensaje = (cuerpo && cuerpo.detalle) || `Error ${respuesta.status}`;
    throw new ErrorApi(mensaje, respuesta.status, cuerpo && cuerpo.campos);
  }
  return cuerpo;
}

function json(metodo, datos) {
  return { method: metodo, headers: { "Content-Type": "application/json" }, body: JSON.stringify(datos) };
}

export const api = {
  salud: () => pedir("/salud"),
  modelo: () => pedir("/modelo"),
  resumen: () => pedir("/resumen"),
  fuentes: () => pedir("/fuentes"),
  imagenes: (fuente, fecha) => pedir(`/fuentes/${fuente}/imagenes${fecha ? `?fecha=${fecha}` : ""}`),
  miniatura: (fuente, nombre) => `${BASE}/fuentes/${fuente}/imagenes/${encodeURIComponent(nombre)}/miniatura`,
  subir: (archivo) => pedir("/subidas", {
    method: "POST",
    headers: { "Content-Type": archivo.type || "application/octet-stream", "X-Nombre-Archivo": encodeURIComponent(archivo.name) },
    body: archivo,
  }),
  analizar: (datos) => pedir("/analisis", json("POST", datos)),
  historial: (parametros = {}) => {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(parametros)) if (v !== undefined && v !== "") q.set(k, v);
    return pedir(`/analisis?${q}`);
  },
  analisis: (id) => pedir(`/analisis/${id}`),
  eliminar: (id) => pedir(`/analisis/${id}`, { method: "DELETE" }),
  archivo: (id, nombre, descargar = false) => `${BASE}/analisis/${id}/archivos/${nombre}${descargar ? "?descargar=true" : ""}`,
  reporte: (id) => `${BASE}/analisis/${id}/reporte`,
  csvFilamentos: (id) => `${BASE}/analisis/${id}/filamentos.csv`,
  csvHistorial: () => `${BASE}/analisis.csv`,
  alertas: (pendientes = false) => pedir(`/alertas?pendientes=${pendientes}`),
  marcarAlerta: (id, revisada) => pedir(`/alertas/${id}`, json("PATCH", { revisada })),
  recomendacion: (id) => pedir(`/alertas/${id}/recomendacion`),
  notificar: (id, datos) => pedir(`/alertas/${id}/notificaciones`, json("POST", datos)),
  notificaciones: () => pedir("/notificaciones"),
  reglas: () => pedir("/reglas"),
  guardarRegla: (id, datos) => pedir(`/reglas/${id}`, json("PUT", datos)),
};
