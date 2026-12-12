// Pruebas de las funciones puras de la interfaz. Se corren con: node --test plataforma/frontend/tests
import assert from "node:assert/strict";
import { test } from "node:test";

import { clasePixel, contarSobreUmbral, decimalesDelPaso, esc, escalaEje, fechaCorta, fechaObs, horaUTC, num, porcentaje } from "../js/util.js";

test("formato de números con coma decimal", () => {
  assert.equal(num(0.5134, 3), "0,513");
  assert.equal(num(12345.6, 1), "12 345,6");
  assert.equal(num(null), "no disponible");
  assert.equal(porcentaje(1.6), "1,60 %");
});

test("fechas GONG en texto legible", () => {
  assert.equal(fechaObs("2014-06-09 19:58:54"), "9 jun 2014, 19:58 UTC");
  assert.equal(fechaObs(null), "sin fecha");
  assert.equal(horaUTC("2026-12-07 01:04:42"), "01:04 UTC");
  assert.equal(fechaCorta("2013-02-19 06:31:34"), "19 feb 2013");
});

test("el texto se escapa antes de insertarlo como HTML", () => {
  assert.equal(esc('<img src=x onerror="a">'), "&lt;img src=x onerror=&quot;a&quot;&gt;");
});

test("conteo de píxeles sobre el umbral en datos RGBA", () => {
  // cuatro píxeles RGBA con probabilidades 0, 0,4, 0,6 y 1
  const datos = new Uint8ClampedArray([0, 0, 0, 255, 102, 102, 102, 255, 153, 153, 153, 255, 255, 255, 255, 255]);
  assert.equal(contarSobreUmbral(datos, 0.5), 2);
  assert.equal(contarSobreUmbral(datos, 0.05), 3);
});

test("clase de cada píxel frente a la referencia", () => {
  assert.equal(clasePixel(true, true), 1);
  assert.equal(clasePixel(true, false), 2);
  assert.equal(clasePixel(false, true), 3);
  assert.equal(clasePixel(false, false), 0);
});

test("escala de ejes con números redondos", () => {
  assert.deepEqual(escalaEje(1.37), { maximo: 1.5, paso: 0.5 });
  assert.deepEqual(escalaEje(0), { maximo: 1, paso: 0.25 });
  // Rótulos exactos de las marcas: 0,25 necesita 2 decimales (antes salía "0,3")
  assert.equal(decimalesDelPaso(0.25), 2);
  assert.equal(decimalesDelPaso(0.5), 1);
  assert.equal(decimalesDelPaso(2), 0);
  assert.equal(decimalesDelPaso(2.5), 1);
  assert.equal(decimalesDelPaso(0.05), 2);
});
