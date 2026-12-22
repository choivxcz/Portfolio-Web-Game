import { LookupTexture } from "postprocessing";
import type { Grade } from "../config";

const toLinear = (s: number) => (s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4));
const toSRGB = (l: number) => (l <= 0.0031308 ? l * 12.92 : 1.055 * Math.pow(l, 1 / 2.4) - 0.055);
const smooth = (a: number, b: number, x: number) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

/**
 * Bake a colour grade into 3D-LUT data (sRGB in, sRGB out; r fastest, as LookupTexture expects).
 * The grade: vibrance (lifts muted colours most), shadow/highlight tints split by luminance,
 * and an S-curve. Any authored .cube LUT can replace this later; the effect only sees the texture.
 */
export function bakeGrade(g: Grade, size = 32): Float32Array {
  const data = new Float32Array(size ** 3 * 4);
  const s = 1 / (size - 1);
  const c = [0, 0, 0];
  for (let b = 0; b < size; b++)
    for (let gr = 0; gr < size; gr++)
      for (let r = 0; r < size; r++) {
        c[0] = toLinear(r * s); c[1] = toLinear(gr * s); c[2] = toLinear(b * s);
        const l = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
        const sat = Math.max(...c) - Math.min(...c);
        const k = 1 + g.vibrance * (1 - sat);
        const t = smooth(0.04, 0.55, l);
        const i = (r + gr * size + b * size * size) * 4;
        for (let ch = 0; ch < 3; ch++) {
          let v = Math.max(l + (c[ch] - l) * k, 0);
          v *= g.shadows[ch] + (g.highlights[ch] - g.shadows[ch]) * t;
          let p = Math.pow(v, 1 / 2.2);
          p = p + (p * p * (3 - 2 * p) - p) * g.contrast;
          data[i + ch] = Math.min(1, Math.max(0, toSRGB(Math.pow(Math.max(p, 0), 2.2))));
        }
        data[i + 3] = 1;
      }
  return data;
}

/** The grade as a LUT texture for postprocessing's LUT3DEffect. */
export function gradeLUT(g: Grade, size = 32): LookupTexture {
  const lut = new LookupTexture(bakeGrade(g, size), size);
  lut.needsUpdate = true;
  return lut;
}
