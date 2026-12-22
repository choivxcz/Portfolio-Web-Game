import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { rng } from "../../utils/random";
import { ENV } from "../config";
import { LIGHT } from "../lightState";
import { CLOUD_GLSL, CLOUD_MAP, CLOUD_MAP_GLSL, CLOUD_UNIFORMS, cloudBakeMaterial } from "./clouds";

export const SUN_DIR = new THREE.Vector3(0.55, 0.72, 0.42).normalize();
/**
 * Sky colours for the current time of day (set by lighting.ts). The horizon is the
 * haze colour, so distant land melts into the sky; `warm` is the haze toward the sun.
 */
export const SKY = {
  top: ENV.sky.top as string,
  mid: ENV.sky.mid as string,
  horizon: ENV.haze.color as string,
  bottom: ENV.sky.bottom as string,
  halo: ENV.sky.sunHalo as string,
  warm: ENV.haze.warm as string,
};

/**
 * The sky's gradient shader. Also rendered (without the sun disc, which the sun light
 * already supplies) into the probe that lights the world (skyLight.ts).
 */
export function skyMaterial(sky: typeof SKY = SKY, sun: THREE.Vector3 = SUN_DIR, disc = 1, clouds = 0) {
  // cloud colours follow the time of day: sunlit tops take the preset's cloud colour,
  // undersides a cool lavender mixed with the sky, dimmed with it at dusk and night
  const lit = new THREE.Color(LIGHT.p.clouds);
  const [sr, sg, sb] = ENV.clouds.shade;
  const shade = new THREE.Color(`rgb(${sr},${sg},${sb})`).lerp(new THREE.Color(sky.mid), 0.35).multiplyScalar(Math.min(1, (lit.r * 0.2126 + lit.g * 0.7152 + lit.b * 0.0722) * 1.1));
  return new THREE.ShaderMaterial({
    defines: clouds ? { CLOUDS: "" } : {},
    side: THREE.BackSide,
    depthWrite: false,
    toneMapped: false,
    uniforms: {
      uTop: { value: new THREE.Color(sky.top) },
      uMid: { value: new THREE.Color(sky.mid) },
      uHorizon: { value: new THREE.Color(sky.horizon) },
      uBottom: { value: new THREE.Color(sky.bottom) },
      uWarm: { value: new THREE.Color(sky.warm) },
      uHalo: { value: new THREE.Color(sky.halo).multiplyScalar(disc) },
      uWarmPower: { value: ENV.haze.warmPower },
      uSun: { value: sun },
      uCloudLit: { value: lit },
      uCloudShade: { value: shade },
      ...CLOUD_UNIFORMS,
      ...CLOUD_MAP,
    },
    vertexShader: `varying vec3 vDir;
varying vec3 vWorld;
void main(){ vDir = position; vWorld = (modelMatrix * vec4(position, 1.0)).xyz; vec4 p = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_Position = p.xyww; }`,
    fragmentShader: `uniform vec3 uTop; uniform vec3 uMid; uniform vec3 uHorizon; uniform vec3 uBottom; uniform vec3 uWarm; uniform vec3 uHalo;
uniform float uWarmPower; uniform vec3 uSun; varying vec3 vDir; varying vec3 vWorld;
uniform vec3 uCloudLit; uniform vec3 uCloudShade;
${CLOUD_GLSL}
${CLOUD_MAP_GLSL}
void main(){
  vec3 d = normalize(vDir);
  float h = d.y;
  // three bands: pale horizon, clear mid-blue, deep zenith
  float a = clamp(h, 0.0, 1.0);
  vec3 col = mix(uHorizon, uMid, smoothstep(0.0, 0.32, pow(a, 0.75)));
  col = mix(col, uTop, smoothstep(0.18, 0.85, a));
  // the horizon warms toward the sun, matching the haze on the land (atmosphere.ts)
  vec3 sunFlat = normalize(vec3(uSun.x, 0.0, uSun.z));
  float toSun = pow(max(dot(normalize(vec3(d.x, 0.0, d.z) + 1e-5), sunFlat), 0.0), uWarmPower);
  col = mix(col, uWarm, toSun * 0.55 * (1.0 - smoothstep(0.0, 0.3, a)));
  col = mix(col, uBottom, smoothstep(0.0, -0.3, h));
  float s = max(dot(d, uSun), 0.0);
  // sun disc, a soft halo and a wide glow
  col += uHalo * (pow(s, 1400.0) * 4.0 + pow(s, 90.0) * 0.4 + pow(s, 12.0) * 0.16 + pow(s, 3.0) * 0.06);
  #ifdef CLOUDS
  vec3 vd = normalize(vWorld - cameraPosition);
  if (vd.y > 0.0) {
    float horizon = smoothstep(0.0, 0.07, vd.y);
    float far = 1.0 - smoothstep(0.03, 0.38, vd.y); // distant cloud melts into the haze
    float sunAng = max(dot(vd, uSun), 0.0);
    // thin, wind-combed cirrus high above
    vec2 cx = cameraPosition.xz + vd.xz * ((${ENV.clouds.cirrus.altitude.toFixed(1)} - cameraPosition.y) / vd.y);
    float ci = cloudMapAt(cx, ${ENV.clouds.map.cirrusExtent.toFixed(1)}).g;
    col = mix(col, mix(uCloudLit, col, far * 0.6), ci * ${ENV.clouds.cirrus.amount.toFixed(3)} * horizon);
    // towering cumulus banks along the horizon, shaped in direction space (no perspective smear):
    // a ragged skyline of rounded tops, sunlit above and toward the sun, lavender at the base
    vec2 ring = normalize(vd.xz + 1e-5);
    float az = atan(ring.y, ring.x) * ${ENV.clouds.bank.width.toFixed(2)} + uCloudDrift.x * 0.00025;
    // rounded lobes meeting at creases: each octave is a row of half-discs (1 - x^2 bumps)
    float lobes = 0.0, amp = 0.55, fq = 1.0;
    for (int i = 0; i < 3; i++) {
      float x = fract(az * fq + float(i) * 0.37) * 2.0 - 1.0;
      float h = cloudNoise(vec2(floor(az * fq + float(i) * 0.37), float(i) * 7.1));
      lobes += amp * sqrt(max(1.0 - x * x, 0.0)) * (0.35 + 0.65 * h);
      amp *= 0.5; fq *= 2.3;
    }
    // where the bank rises at all: big gaps of open sky between massifs
    float mass = smoothstep(0.4, 0.68, cloudFbm(ring * 1.7 + 4.0, 2));
    float top = mass * (${ENV.clouds.bank.base.toFixed(3)} + ${ENV.clouds.bank.height.toFixed(3)} * lobes); // tapers to nothing between massifs
    float bank = smoothstep(top + 0.004, top - 0.004, vd.y) * step(0.001, mass);
    if (bank > 0.0) {
      float up = clamp(vd.y / max(top, 1e-3), 0.0, 1.0);
      float side = dot(ring, normalize(uCloudSun.xz + 1e-4)) * 0.5 + 0.5;
      // puffs inside the bank, each lit along its upper edge
      vec2 pq = vec2(az, vd.y * ${ENV.clouds.bank.width.toFixed(2)}) * 7.0; // same scale both ways: round puffs, not stripes
      float pf = cloudFbm(pq, 2);
      float rim = clamp((pf - cloudFbm(pq - vec2(0.0, 0.3), 2)) * 4.0, -1.0, 1.0);
      vec3 bc = mix(uCloudShade, uCloudLit, smoothstep(0.0, 0.85, 0.2 + up * 0.55 + side * 0.3 + rim * 0.25));
      bc += uCloudLit * pow(sunAng, 5.0) * 0.6;
      bc = mix(bc, col, 0.12 + 0.4 * (1.0 - smoothstep(0.0, 0.1, vd.y)));
      col = mix(col, bc, bank);
    }
    // cumulus: density, then light from how much cloud lies toward the sun
    vec2 xz = cameraPosition.xz + vd.xz * ((CLOUD_ALT - cameraPosition.y) / vd.y);
    vec4 cm = cloudMapAt(xz, ${ENV.clouds.map.extent.toFixed(1)});
    float dens = cm.r;
    if (dens > 0.002) {
      // sunward side bright, the far side and thick cores in soft lavender shade (baked: cm.b)
      float lit = cm.b;
      lit = mix(lit, 1.0, (1.0 - dens) * 0.5); // thin edges let light through
      vec3 cc = mix(uCloudShade, uCloudLit, smoothstep(0.1, 0.75, lit));
      // bright rims on clouds near the sun
      cc += uCloudLit * pow(sunAng, 6.0) * (1.0 - dens * 0.7) * 0.9;
      cc = mix(cc, col, far * 0.65);
      col = mix(col, cc, dens * horizon);
    }
  }
  #endif
  gl_FragColor = vec4(col, 1.0);
  #include <colorspace_fragment>
}`,
  });
}

function SkyDome({ detail, animate }: { detail: number; animate: boolean }) {
  const material = useMemo(() => skyMaterial(SKY, SUN_DIR, 1, detail), [detail]);
  const bake = useMemo(() => {
    const M = ENV.clouds.map;
    const target = new THREE.WebGLRenderTarget(M.size, M.size, { depthBuffer: false });
    const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), cloudBakeMaterial(detail));
    quad.frustumCulled = false;
    return { target, quad, cam: new THREE.Camera(), frame: 0 };
  }, [detail]);
  useEffect(() => {
    CLOUD_MAP.uCloudMap.value = bake.target.texture; // here, not in useMemo: StrictMode builds two and keeps one
    return () => { bake.target.dispose(); bake.quad.geometry.dispose(); (bake.quad.material as THREE.Material).dispose(); };
  }, [bake]);
  useFrame(({ gl, camera }, dt) => {
    if (bake.frame++ % ENV.clouds.map.every === 0) {
      // snap the window to whole texels so the baked clouds don't shimmer as the camera moves
      const texel = (2 * ENV.clouds.map.extent) / ENV.clouds.map.size;
      CLOUD_MAP.uCloudCenter.value.set(Math.round(camera.position.x / texel) * texel, Math.round(camera.position.z / texel) * texel);
      const prev = gl.getRenderTarget();
      gl.setRenderTarget(bake.target);
      gl.render(bake.quad, bake.cam);
      gl.setRenderTarget(prev);
    }
    const c = CLOUD_UNIFORMS;
    c.uCloudSun.value.x = SUN_DIR.x;
    c.uCloudSun.value.y = SUN_DIR.y;
    c.uCloudSun.value.z = SUN_DIR.z;
    if (!animate) return;
    c.uCloudDrift.value.x += ENV.clouds.wind[0] * dt;
    c.uCloudDrift.value.y += ENV.clouds.wind[1] * dt;
  });
  // drawn after the opaque land so only sky pixels run the cloud shader (it sits on the far plane)
  return (
    <mesh material={material} frustumCulled={false} renderOrder={900}>
      <sphereGeometry args={[1500, 32, 16]} />
    </mesh>
  );
}

function Stars({ animate }: { animate: boolean }) {
  const ref = useRef<THREE.Points>(null);
  const { geometry, material } = useMemo(() => {
    const r = rng(91);
    const n = 1400;
    const pos = new Float32Array(n * 3);
    const size = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      // uniform over the upper hemisphere, thinning toward the horizon
      const y = Math.pow(r(), 0.7) * 0.95 + 0.05;
      const a = r() * Math.PI * 2;
      const rad = Math.sqrt(1 - y * y);
      pos.set([Math.cos(a) * rad * 1400, y * 1400, Math.sin(a) * rad * 1400], i * 3);
      size[i] = r() < 0.06 ? 3.2 : 1.2 + r() * 1.3;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
    const m = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      toneMapped: false,
      uniforms: { uTime: { value: 0 }, uAmount: { value: LIGHT.p.stars }, ...CLOUD_UNIFORMS },
      vertexShader: /* glsl */ `
attribute float aSize;
uniform float uTime;
varying float vTw;
${CLOUD_GLSL}
void main(){
  vec4 p = projectionMatrix * viewMatrix * vec4(position + cameraPosition, 1.0);
  gl_Position = p.xyww;
  vTw = 0.65 + 0.35 * sin(uTime * (1.0 + fract(aSize * 7.3) * 2.0) + position.x);
  // hidden behind the clouds
  vec3 d = normalize(position);
  vTw *= 1.0 - cloudDensity(cameraPosition.xz + d.xz * ((CLOUD_ALT - cameraPosition.y) / max(d.y, 0.02)), 3);
  gl_PointSize = aSize;
}`,
      fragmentShader: /* glsl */ `
uniform float uAmount;
varying float vTw;
void main(){
  float d = length(gl_PointCoord - 0.5);
  float a = smoothstep(0.5, 0.1, d) * vTw * uAmount;
  gl_FragColor = vec4(vec3(0.9, 0.94, 1.0), a);
}`,
    });
    return { geometry: g, material: m };
  }, []);
  useFrame((_, dt) => {
    if (animate) material.uniforms.uTime.value += dt;
  });
  return <points ref={ref} geometry={geometry} material={material} frustumCulled={false} renderOrder={-1} userData={{ noReflect: true }} />;
}

/** Sky dome with its clouds (`detail` = noise octaves of the cumulus), and stars at night. */
export function Sky({ detail, animate }: { detail: number; animate: boolean }) {
  return (
    <>
      <SkyDome detail={detail} animate={animate} />
      {LIGHT.p.stars > 0 && <Stars animate={animate} />}
    </>
  );
}
