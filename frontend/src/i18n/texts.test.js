import { expect, it } from "vitest";
import english from "./en.json";

const sources = import.meta.glob("../**/*.{js,jsx}", { eager: true, import: "default", query: "?raw" });

it("has an English version of every text shown on screen", () => {
  const missing = new Set();
  for (const [file, code] of Object.entries(sources)) {
    if (file.includes(".test.")) continue;
    for (const [, text] of code.matchAll(/\bt\("((?:[^"\\]|\\.)*)"/g)) if (!(text in english)) missing.add(`${file}: ${text}`);
    for (const [, one, many] of code.matchAll(/\bcount\([^"]*"([^"]+)", "([^"]+)"\)/g)) for (const text of [one, many]) if (!(text in english)) missing.add(`${file}: ${text}`);
  }
  expect([...missing]).toEqual([]);
});

it("keeps the accents in Spanish texts", () => {
  const broken = /\b(contrasena|sesion|configuracion|ubicacion|descripcion|navegacion|coleccion|conexion|dias?|unicas?|aun no|comun|epico)\b/i;
  expect(Object.keys(english).filter((text) => broken.test(text))).toEqual([]);
});
