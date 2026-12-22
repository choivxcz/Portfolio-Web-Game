import * as THREE from "three";
import { ENV } from "../config";

/**
 * Clouds: one noise field shared by the sky shader (Sky.tsx), which draws it, and by every
 * lit surface, which reads it as a moving cloud shadow. Because both sample the same field,
 * a shadow on the meadow sits under the cloud that casts it.
 *
 * The cumulus layer is a flat sheet `altitude` metres up; a point's cloud cover is the
 * field at the place where its line to the sun crosses that sheet.
 *
 * The uniform values are plain objects, not THREE vectors, on purpose: three copies vector
 * uniforms into each built-in material, but shares plain objects, so one update per frame
 * reaches every material (toonShading.ts adds these to the toon shader).
 */
export const CLOUD_UNIFORMS = {
  uCloudDrift: { value: { x: 0, y: 0 } },
  uCloudSun: { value: { x: 0, y: 1, z: 0 } },
};

const C = ENV.clouds;
const f = (n: number) => n.toFixed(6);

/** GLSL: the cloud field, its shadow, and their uniforms. Include once per shader. */
export const CLOUD_GLSL = /* glsl */ `
uniform vec2 uCloudDrift;
uniform vec3 uCloudSun;
#define CLOUD_ALT ${f(C.altitude)}
float cloudHash(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float cloudNoise(vec2 p){
  vec2 i = floor(p); vec2 u = fract(p); u = u * u * (3.0 - 2.0 * u);
  return mix(mix(cloudHash(i), cloudHash(i + vec2(1.0, 0.0)), u.x), mix(cloudHash(i + vec2(0.0, 1.0)), cloudHash(i + vec2(1.0, 1.0)), u.x), u.y);
}
float cloudFbm(vec2 p, int octaves){
  float s = 0.0, a = 0.5;
  for (int i = 0; i < 6; i++) { if (i >= octaves) break; s += a * cloudNoise(p); p = p * 2.03 + 17.1; a *= 0.5; }
  return s;
}
// cumulus density (0..1) over a point of the cloud sheet (world x, z)
float cloudDensity(vec2 xz, int octaves){
  vec2 p = (xz + uCloudDrift) * ${f(C.scale)};
  // domain warp: billows instead of round blobs
  p += vec2(cloudNoise(p * 0.7 + 3.1), cloudNoise(p * 0.7 - 5.7)) * ${f(C.warp * 0.75)}; // one tap per axis: warp is low-frequency anyway
  // billows: folded noise gives rounded, cauliflower edges instead of smooth smears
  float n = cloudFbm(p, octaves);
  float b = 1.0 - abs(cloudNoise(p * 2.7 + 9.3) * 2.0 - 1.0);
  n = n + (b - 0.5) * 0.16 * smoothstep(${f(C.cover - 0.12)}, ${f(C.cover + 0.1)}, n);
  return smoothstep(${f(C.cover)}, ${f(C.cover + C.softness)}, n);
}
// cheap 2-octave estimate of cloudDensity, for shadows and sunward light; same warp, so it lines up with the clouds
float cloudDensityLite(vec2 xz){
  vec2 p = (xz + uCloudDrift) * ${f(C.scale)};
  p += vec2(cloudNoise(p * 0.7 + 3.1), cloudNoise(p * 0.7 - 5.7)) * ${f(C.warp * 0.75)};
  // 2 octaves sum to at most 0.75 vs ~0.97 for the full field: rescale so cover means the same
  return smoothstep(${f(C.cover - 0.04)}, ${f(C.cover + C.softness + 0.04)}, cloudFbm(p, 2) * 1.29);
}
// cirrus streaks (0..1) over a point of the high cirrus sheet
float cirrusDensity(vec2 cx){
  vec2 cp = (cx + uCloudDrift * 2.0) * ${f(C.cirrus.scale)};
  return smoothstep(0.52, 0.8, cloudFbm(vec2(cp.x * 0.35, cp.y * 2.2) + cloudNoise(cp * 1.3) * 0.75, 3));
}
// share of sunlight that gets through the clouds to a world position (1 = clear)
float cloudShadow(vec3 wp){
  if (uCloudSun.y < 0.05) return 1.0;
  vec2 xz = wp.xz + uCloudSun.xz * ((CLOUD_ALT - wp.y) / uCloudSun.y);
  return 1.0 - ${f(C.shadow)} * cloudDensityLite(xz);
}
`;

/**
 * The cloud field baked into a texture around the camera (rebaked every few frames by Sky.tsx):
 * r = cumulus density, g = cirrus, b = how sunlit the cumulus is. The sky then reads it with
 * two texture taps per pixel instead of ~30 noise evaluations.
 */
export const CLOUD_MAP = {
  uCloudMap: { value: null as THREE.Texture | null },
  uCloudCenter: { value: new THREE.Vector2() },
};

/** GLSL for shaders that read the baked map; returns density/cirrus/lit at a sky direction. */
export const CLOUD_MAP_GLSL = /* glsl */ `
uniform sampler2D uCloudMap;
uniform vec2 uCloudCenter;
vec4 cloudMapAt(vec2 xz, float extent){
  vec2 uv = (xz - uCloudCenter) / (2.0 * extent) + 0.5;
  float edge = 1.0 - smoothstep(0.4, 0.5, max(abs(uv.x - 0.5), abs(uv.y - 0.5)));
  return texture2D(uCloudMap, uv) * edge;
}
`;

/** Material that bakes the cloud field over the camera-centred windows (fullscreen quad). */
export function cloudBakeMaterial(octaves: number) {
  const M = C.map;
  return new THREE.ShaderMaterial({
    uniforms: { ...CLOUD_UNIFORMS, uCloudCenter: CLOUD_MAP.uCloudCenter },
    depthTest: false,
    depthWrite: false,
    vertexShader: "varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }",
    fragmentShader: `varying vec2 vUv;
uniform vec2 uCloudCenter;
${CLOUD_GLSL}
void main(){
  vec2 xz = uCloudCenter + (vUv - 0.5) * ${f(2 * M.extent)};
  float dens = cloudDensity(xz, ${octaves});
  float toward = cloudDensityLite(xz + normalize(uCloudSun.xz + 1e-4) * ${f(C.sunStep)});
  float lit = exp(-toward * 2.0) * (1.0 - 0.35 * smoothstep(0.6, 1.0, dens));
  float ci = cirrusDensity(uCloudCenter + (vUv - 0.5) * ${f(2 * M.cirrusExtent)});
  gl_FragColor = vec4(dens, ci, lit, 1.0);
}`,
  });
}
