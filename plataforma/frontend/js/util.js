// Utilidades sin dependencias del navegador, para poder probarlas con node --test.

// Número con coma decimal y espacio como separador de miles (formato del informe)
export function num(valor, decimales = 2) {
  if (valor === null || valor === undefined || Number.isNaN(valor)) return "no disponible";
  const partes = Number(valor).toFixed(decimales).split(".");
  partes[0] = partes[0].replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  return partes.join(",");
}

export function entero(valor) {
  return num(valor, 0);
}

export function porcentaje(valor, decimales = 2) {
  return `${num(valor, decimales)} %`;
}

const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

// "2014-06-09 19:58:54" -> "9 jun 2014, 19:58 UTC"
export function fechaObs(texto) {
  if (!texto) return "sin fecha";
  const m = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(texto);
  if (!m) return texto;
  return `${Number(m[3])} ${MESES[Number(m[2]) - 1]} ${m[1]}, ${m[4]}:${m[5]} UTC`;
}

// Solo el día, para el eje de un gráfico: "2013-02-19 06:31:34" -> "19 feb 2013"
export function fechaCorta(texto) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(texto || "");
  if (!m) return texto || "";
  return `${Number(m[3])} ${MESES[Number(m[2]) - 1]} ${m[1]}`;
}

// Fecha local de un análisis ("2026-12-07T10:31:02")
export function fechaLocal(texto) {
  if (!texto) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(texto);
  if (!m) return texto;
  return `${Number(m[3])} ${MESES[Number(m[2]) - 1]} ${m[1]}, ${m[4]}:${m[5]}`;
}

export function horaUTC(texto) {
  const m = /(\d{2}):(\d{2})/.exec(texto || "");
  return m ? `${m[1]}:${m[2]} UTC` : "";
}

// Escapa texto antes de insertarlo como HTML (evita inyección de marcado)
export function esc(texto) {
  return String(texto ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

// Cuenta los píxeles con probabilidad >= umbral. datos: canal de 8 bits (0 a 255).
// Es la misma regla que usa el backend (p >= umbral), aplicada a la imagen de 1024 px.
export function contarSobreUmbral(datos, umbral, paso = 4) {
  const limite = Math.round(umbral * 255);
  let total = 0;
  for (let i = 0; i < datos.length; i += paso) {
    if (datos[i] >= limite) total += 1;
  }
  return total;
}

// Clasifica cada píxel frente a la referencia: 1 acierto, 2 falso positivo, 3 omisión, 0 fondo
export function clasePixel(pred, ref) {
  if (pred && ref) return 1;
  if (pred && !ref) return 2;
  if (!pred && ref) return 3;
  return 0;
}

export function retrasar(funcion, ms = 200) {
  let temporizador = null;
  return (...args) => {
    clearTimeout(temporizador);
    temporizador = setTimeout(() => funcion(...args), ms);
  };
}

// Escala "bonita" para ejes: devuelve el máximo redondeado y el paso de las marcas
export function escalaEje(maximo, marcas = 4) {
  if (!maximo || maximo <= 0) return { maximo: 1, paso: 0.25 };
  const bruto = maximo / marcas;
  const potencia = Math.pow(10, Math.floor(Math.log10(bruto)));
  const opciones = [1, 2, 2.5, 5, 10];
  let paso = potencia;
  for (const o of opciones) {
    if (o * potencia >= bruto) { paso = o * potencia; break; }
  }
  return { maximo: Math.ceil(maximo / paso) * paso, paso };
}

// Decimales que necesita el paso de un eje para escribirse exacto: 0,25 necesita 2; 0,5, uno; 2, ninguno.
// Antes se usaba 1 decimal para todo paso menor que 1, y las marcas 0,25 y 0,75 salían como "0,3" y "0,8".
export function decimalesDelPaso(paso) {
  for (let decimales = 0; decimales < 4; decimales += 1) {
    const escalado = paso * Math.pow(10, decimales);   // 0,25 por 100 = 25: con 2 decimales ya es un entero
    // Se compara con un margen mínimo porque la coma flotante no es exacta (0,05 por 100 da 5,000000000000001)
    if (Math.abs(escalado - Math.round(escalado)) < 1e-9) return decimales;
  }
  return 4;
}
