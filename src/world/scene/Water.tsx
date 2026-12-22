import { useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import * as THREE from "three";
import { SKY_LIGHT } from "./SkyLight";
import { CLOUD_GLSL, CLOUD_UNIFORMS } from "./clouds";
import { ENV, WATER_LEVEL, WORLD_SIZE } from "../config";
import { HEIGHT_GLSL, heightUniforms } from "./heightmap";
import { terrainHeight } from "../terrain";
import { SKY, SUN_DIR } from "./Sky";

/**
 * Lake and stream. Clear turquoise shallows over sand, deep blue further out,
 * a sky reflection that strengthens at grazing angles, sun glints, drifting
 * anime-style ripple streaks and a crisp foam line at the shore.
 *
 * On High quality the reflection is real: the scene is drawn from a mirrored
 * camera into a half-resolution texture each frame (grass and water skipped).
 */
const VERT = /* glsl */ `
#include <fog_pars_vertex>
${HEIGHT_GLSL}
uniform mat4 uReflMatrix;
uniform float uTime;
uniform vec4 uWaves; // height, wavelength, speed, depth at full height
varying vec3 vWorld;
varying vec4 vRefl;
varying float vWave;
void main(){
  vec4 wp = modelMatrix * vec4(position, 1.0);
  // rolling swells: three crossing wave trains, calm in the shallows, tallest out deep
  float depth = ${WATER_LEVEL.toFixed(2)} - sampleField(wp.xz).x;
  float reach = smoothstep(0.2, uWaves.w, depth);
  float k = 6.2831 / uWaves.y;
  float t = uTime * uWaves.z;
  float w = sin(dot(wp.xz, vec2(0.8, 0.6)) * k - t) * 0.5
          + sin(dot(wp.xz, vec2(-0.45, 0.89)) * k * 1.37 - t * 1.2) * 0.3
          + sin(dot(wp.xz, vec2(0.97, -0.26)) * k * 0.71 - t * 0.8) * 0.2;
  wp.y += w * uWaves.x * reach;
  vWave = (w * 0.5 + 0.5) * reach;
  vWorld = wp.xyz;
  vRefl = uReflMatrix * wp;
  vec4 mvPosition = viewMatrix * wp;
  gl_Position = projectionMatrix * mvPosition;
  #include <fog_vertex>
}`;

const FRAG = /* glsl */ `
${HEIGHT_GLSL}
#include <fog_pars_fragment>
uniform float uTime;
uniform vec3 uSun;
uniform vec3 uShallow;
uniform vec3 uDeep;
uniform vec3 uSkyTop;
uniform vec3 uSkyHorizon;
uniform sampler2D uRefl;
uniform float uUseRefl;
uniform sampler2D uRefr; // the lake bed alone, seen from the camera (High only)
uniform float uUseRefr;
uniform vec2 uScreen;
uniform sampler2D uNormals; // tiling ripple normals (xy in rg)
varying float vWave;
uniform vec3 uLight; // sun + sky, relative to midday (SkyLight.tsx)
${CLOUD_GLSL}
varying vec3 vWorld;
varying vec4 vRefl;
float hash2(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float vnoise(vec2 p){ vec2 i = floor(p); vec2 f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(hash2(i), hash2(i+vec2(1,0)), f.x), mix(hash2(i+vec2(0,1)), hash2(i+vec2(1,1)), f.x), f.y); }
void main(){
  float depth = ${WATER_LEVEL.toFixed(2)} - sampleField(vWorld.xz).x;
  if (depth < -0.02) discard;
  vec2 p = vWorld.xz;
  float t = uTime;
  vec3 n = normalize(vec3(
    cos(p.x * 0.31 + t * 1.1) * 0.05 + cos((p.x + p.y) * 0.83 + t * 1.6) * 0.035 + cos(p.x * 2.1 - t * 2.3) * 0.015,
    1.0,
    cos(p.y * 0.37 - t * 0.9) * 0.05 + cos((p.x - p.y) * 0.71 - t * 1.3) * 0.035 + cos(p.y * 2.4 + t * 2.1) * 0.015));
  // fine ripples: two normal-map layers drifting across each other, so close-up water isn't uniform
  vec2 r1 = texture2D(uNormals, p * 0.09 + vec2(t * 0.021, t * 0.013)).rg * 2.0 - 1.0;
  vec2 r2 = texture2D(uNormals, p * 0.23 + vec2(-t * 0.017, t * 0.029)).rg * 2.0 - 1.0;
  n = normalize(n + vec3(r1.x + r2.x * 0.6, 0.0, r1.y + r2.y * 0.6) * 0.11);
  vec3 viewDir = normalize(cameraPosition - vWorld);
  float fres = 0.08 + 0.92 * pow(1.0 - max(dot(n, viewDir), 0.0), 3.0);

  // body colour: turquoise shallows → deep blue
  float dt = smoothstep(0.0, 4.0, depth);
  vec3 body = mix(uShallow, uDeep, dt);
  // sunlight caustics rippling over the bed of the shallows
  vec2 cp = p * 0.6;
  float web = abs(sin(cp.x + sin(cp.y * 1.3 + t * 0.8) * 1.2) * sin(cp.y + sin(cp.x * 1.1 - t * 0.7) * 1.2));
  float caustic = smoothstep(0.82, 0.98, 1.0 - web);
  body += vec3(0.32, 0.36, 0.28) * caustic * (1.0 - smoothstep(0.2, 2.6, depth));
  if (uUseRefr > 0.5) {
    // refraction: the bed, bent by the ripples, fading into the water's colour with depth.
    // The bed is already lit, so undo the uLight applied to the whole surface below.
    vec2 suv = gl_FragCoord.xy / uScreen + n.xz * 0.05 * smoothstep(0.0, 1.2, depth);
    vec3 bed = texture2D(uRefr, suv).rgb / max(uLight, vec3(0.05));
    vec3 tinted = bed * mix(vec3(1.0), uShallow * 1.6, 0.45) + vec3(0.32, 0.36, 0.28) * caustic * 0.5;
    body = mix(tinted, body, smoothstep(0.25, 3.2, depth));
  }

  // what the surface reflects: the real scene on High, otherwise the sky gradient
  vec3 r = reflect(-viewDir, n);
  vec3 sky = mix(uSkyHorizon, uSkyTop, pow(clamp(r.y, 0.0, 1.0), 0.5));
  vec3 refl = sky;
  if (uUseRefl > 0.5) {
    vec4 uv = vRefl;
    uv.xy += n.xz * 1.6 * uv.w * 0.04;
    refl = texture2DProj(uRefl, uv).rgb;
  }
  // reflections read a touch darker and bluer than what they mirror
  refl *= vec3(0.8, 0.88, 0.98);
  // shallow water shows its colour and the bed; deep open water mirrors more
  float reflAmt = clamp(fres * 0.8, 0.0, 0.62) * mix(0.35, 1.0, smoothstep(0.2, 2.0, depth));
  vec3 col = mix(body, refl, reflAmt);

  // white crests riding the tops of the swells
  col = mix(col, vec3(0.94, 0.98, 1.0), smoothstep(0.72, 0.95, vWave) * 0.5);
  // sun glint
  vec3 h = normalize(uSun + viewDir);
  col += vec3(1.0, 0.96, 0.85) * pow(max(dot(n, h), 0.0), 600.0) * 3.0 * cloudShadow(vWorld);

  // drifting ripple streaks: thin bright lines, more where the water is deeper
  float w = vnoise(p * 0.18 + vec2(t * 0.05, -t * 0.03)) * 6.0;
  float streak = smoothstep(0.93, 0.985, sin(dot(p, vec2(0.55, 0.83)) * 1.7 + w + t * 0.6));
  col = mix(col, vec3(0.95, 0.99, 1.0), streak * 0.35 * smoothstep(0.3, 1.5, depth));

  // shoreline: a crisp foam band that laps in and out
  float lap = sin(p.x * 1.3 + t * 1.4) * sin(p.y * 1.1 - t * 1.2);
  float edge = 0.09 + lap * 0.03;
  float aa = fwidth(depth) * 1.2 + 0.004;
  float foam = 1.0 - smoothstep(edge - aa, edge + aa, depth);
  col = mix(col, vec3(0.97, 0.99, 1.0), foam * 0.85);

  // clearer in the shallows, so the bed shows through
  float alpha = mix(0.46, 0.95, smoothstep(0.0, 2.6, depth));
  // with refraction the bed is drawn here; keep a little see-through for piers and rocks in the water
  alpha = mix(alpha, mix(0.8, 0.97, smoothstep(0.0, 2.6, depth)), uUseRefr);
  alpha = max(alpha, foam * 0.9);
  col *= uLight;
  gl_FragColor = vec4(col, alpha);
  #include <colorspace_fragment>
  #include <fog_fragment>
}`;

/** Spheres covering every 16 m square of the map that holds water (for "is any water on screen"). */
function waterPools() {
  const step = 16;
  const out: THREE.Sphere[] = [];
  for (let x = -WORLD_SIZE / 2; x < WORLD_SIZE / 2; x += step)
    for (let z = -WORLD_SIZE / 2; z < WORLD_SIZE / 2; z += step) {
      let wet = false;
      for (let i = 0; i < 4 && !wet; i++) for (let j = 0; j < 4 && !wet; j++) wet = terrainHeight(x + (i + 0.5) * 4, z + (j + 0.5) * 4) < WATER_LEVEL;
      if (wet) out.push(new THREE.Sphere(new THREE.Vector3(x + step / 2, WATER_LEVEL, z + step / 2), step * 0.71));
    }
  return out;
}

/** Camera layer holding only what is seen through the water (the terrain): the refraction pass. */
export const REFRACT_LAYER = 5;

/**
 * Tiling ripple normals (256², rg = slope), built once from a sum of tiling waves.
 * Stored as slopes so the shader just adds them to the wave normal.
 */
let ripples: THREE.DataTexture | null = null;
function rippleNormals() {
  if (ripples) return ripples;
  const N = 256;
  const h = new Float32Array(N * N);
  const TAU = Math.PI * 2;
  // integer frequencies keep every wave periodic over the tile, so it repeats without seams
  const waves = [[3, 1, 0.0, 1], [1, 4, 1.3, 0.8], [5, -2, 2.1, 0.5], [-3, 6, 0.7, 0.35], [7, 5, 4.2, 0.25], [-9, 4, 3.3, 0.18], [11, -8, 5.1, 0.12]];
  for (let y = 0; y < N; y++)
    for (let x = 0; x < N; x++) {
      let v = 0;
      for (const [fx, fy, ph, a] of waves) v += a * Math.sin(TAU * (fx * x + fy * y) / N + ph);
      h[y * N + x] = v;
    }
  const data = new Uint8Array(N * N * 4);
  for (let y = 0; y < N; y++)
    for (let x = 0; x < N; x++) {
      const dx = h[y * N + ((x + 1) % N)] - h[y * N + ((x - 1 + N) % N)];
      const dy = h[((y + 1) % N) * N + x] - h[((y - 1 + N) % N) * N + x];
      const k = (y * N + x) * 4;
      data[k] = Math.max(0, Math.min(255, 128 + dx * 160));
      data[k + 1] = Math.max(0, Math.min(255, 128 + dy * 160));
      data[k + 2] = 255;
      data[k + 3] = 255;
    }
  ripples = new THREE.DataTexture(data, N, N);
  ripples.wrapS = ripples.wrapT = THREE.RepeatWrapping;
  ripples.magFilter = THREE.LinearFilter;
  ripples.minFilter = THREE.LinearMipmapLinearFilter;
  ripples.generateMipmaps = true;
  ripples.needsUpdate = true;
  return ripples;
}

/**
 * Refraction (High only): the terrain alone, from the real camera, into a half-size target
 * every few frames, clipped to what lies below the water. The water samples it bent by its
 * ripples. Only the bed is drawn (REFRACT_LAYER), so this is one draw call, not a second scene.
 */
function useRefraction(enabled: boolean, material: THREE.ShaderMaterial) {
  const { gl, scene, camera, size } = useThree();
  const state = useMemo(() => {
    if (!enabled) return null;
    return {
      target: new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType }),
      plane: new THREE.Plane(new THREE.Vector3(0, -1, 0), WATER_LEVEL + 0.3),
      pools: waterPools(),
      frustum: new THREE.Frustum(),
      m4: new THREE.Matrix4(),
      lights: [] as THREE.Object3D[],
      lastScan: -1,
      frame: 0,
    };
  }, [enabled]);
  useEffect(() => {
    if (!state) return;
    const dpr = gl.getPixelRatio();
    state.target.setSize(Math.max(1, Math.round(size.width * dpr * 0.5)), Math.max(1, Math.round(size.height * dpr * 0.5)));
  }, [state, gl, size]);
  useEffect(() => () => state?.target.dispose(), [state]);
  useEffect(() => {
    material.uniforms.uUseRefr.value = state ? 1 : 0;
    material.uniforms.uRefr.value = state ? state.target.texture : null;
  }, [state, material]);
  useFrame(({ clock }) => {
    if (!state) return;
    const cam = camera as THREE.PerspectiveCamera;
    if (cam.position.y < WATER_LEVEL + 0.2) return;
    state.frustum.setFromProjectionMatrix(state.m4.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
    if (!state.pools.some((s) => state.frustum.intersectsSphere(s))) return;
    gl.getDrawingBufferSize(material.uniforms.uScreen.value);
    if (state.frame++ % ENV.reflection.every !== 0) return;
    // lights must share the layer to light the bed (scanned every couple of seconds)
    if (clock.elapsedTime - state.lastScan > 2) {
      state.lastScan = clock.elapsedTime;
      scene.traverse((o) => {
        if ((o as THREE.Light).isLight) o.layers.enable(REFRACT_LAYER);
      });
    }
    const mask = cam.layers.mask;
    const prevTarget = gl.getRenderTarget();
    const prevClip = gl.clippingPlanes;
    const prevShadow = gl.shadowMap.autoUpdate;
    gl.shadowMap.autoUpdate = false;
    gl.clippingPlanes = [state.plane];
    cam.layers.set(REFRACT_LAYER);
    gl.setRenderTarget(state.target);
    gl.clear();
    gl.render(scene, cam);
    cam.layers.mask = mask;
    gl.setRenderTarget(prevTarget);
    gl.clippingPlanes = prevClip;
    gl.shadowMap.autoUpdate = prevShadow;
  });
}

/** Mirrored-camera render of the scene for the water's reflection (High quality only). */
function useReflection(enabled: boolean, material: THREE.ShaderMaterial) {
  const { gl, scene, camera, size } = useThree();
  const state = useMemo(() => {
    if (!enabled) return null;
    const target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType });
    return {
      target,
      cam: new THREE.PerspectiveCamera(),
      plane: new THREE.Plane(new THREE.Vector3(0, 1, 0), -WATER_LEVEL),
      bias: new THREE.Matrix4().set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1),
      hidden: [] as THREE.Object3D[],
      lastScan: -1,
      frame: 0,
      pools: waterPools(),
      frustum: new THREE.Frustum(),
      m4: new THREE.Matrix4(),
    };
  }, [enabled]);

  useEffect(() => {
    if (!state) return;
    const dpr = gl.getPixelRatio();
    state.target.setSize(Math.max(1, Math.round(size.width * dpr * 0.5)), Math.max(1, Math.round(size.height * dpr * 0.5)));
  }, [state, gl, size]);
  useEffect(() => () => state?.target.dispose(), [state]);
  useEffect(() => {
    material.uniforms.uUseRefl.value = state ? 1 : 0;
    material.uniforms.uRefl.value = state ? state.target.texture : null;
  }, [state, material]);

  useFrame(({ clock }) => {
    if (!state) return;
    const cam = camera as THREE.PerspectiveCamera;
    // only bother when water can be in view: the camera is above it
    if (cam.position.y < WATER_LEVEL + 0.2) return;
    // ...and some water is on screen
    state.frustum.setFromProjectionMatrix(state.m4.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse));
    if (!state.pools.some((s) => state.frustum.intersectsSphere(s))) return;
    // refreshed every few frames: the ripples hide the lag, and it halves the cost or better
    if (state.frame++ % ENV.reflection.every !== 0) return;
    // mirror the camera across the water plane
    const m = state.cam;
    m.fov = cam.fov;
    m.aspect = cam.aspect;
    m.near = cam.near;
    m.far = cam.far;
    m.updateProjectionMatrix();
    const fwd = new THREE.Vector3();
    cam.getWorldDirection(fwd);
    m.position.set(cam.position.x, 2 * WATER_LEVEL - cam.position.y, cam.position.z);
    m.up.set(0, -1, 0);
    m.lookAt(m.position.x + fwd.x, m.position.y - fwd.y, m.position.z + fwd.z);
    m.updateMatrixWorld();
    material.uniforms.uReflMatrix.value.copy(state.bias).multiply(m.projectionMatrix).multiply(m.matrixWorldInverse);

    // skip grass, flowers, pollen and the water itself (refreshed every couple of seconds)
    if (clock.elapsedTime - state.lastScan > 2) {
      state.lastScan = clock.elapsedTime;
      state.hidden = [];
      scene.traverse((o) => {
        if (o.userData.noReflect) state.hidden.push(o);
      });
    }
    const was = state.hidden.map((o) => o.visible);
    state.hidden.forEach((o) => (o.visible = false));
    const prevTarget = gl.getRenderTarget();
    const prevClip = gl.clippingPlanes;
    const prevShadow = gl.shadowMap.autoUpdate;
    gl.shadowMap.autoUpdate = false; // reuse this frame's sun shadows
    gl.clippingPlanes = [state.plane]; // nothing below the waterline
    gl.setRenderTarget(state.target);
    gl.clear();
    gl.render(scene, m);
    gl.setRenderTarget(prevTarget);
    gl.clippingPlanes = prevClip;
    gl.shadowMap.autoUpdate = prevShadow;
    state.hidden.forEach((o, i) => (o.visible = was[i]));
  });
}

export function Water({ heightTex, n, reflect }: { heightTex: THREE.DataTexture; n: number; reflect: boolean }) {
  const material = useMemo(
    () =>
      new THREE.ShaderMaterial({
        vertexShader: VERT,
        fragmentShader: FRAG,
        transparent: true,
        depthWrite: false,
        fog: true,
        uniforms: {
          ...THREE.UniformsUtils.clone(THREE.UniformsLib.fog),
          ...heightUniforms(heightTex, n),
          uTime: { value: 0 },
          uSun: { value: SUN_DIR },
          uShallow: { value: new THREE.Color("#2fc6bd") },
          uDeep: { value: new THREE.Color("#1a78b8") },
          uSkyTop: { value: new THREE.Color(SKY.top) },
          uSkyHorizon: { value: new THREE.Color(SKY.horizon) },
          uLight: SKY_LIGHT.uLight,
          ...CLOUD_UNIFORMS,
          uRefl: { value: null },
          uUseRefl: { value: 0 },
          uReflMatrix: { value: new THREE.Matrix4() },
          uRefr: { value: null },
          uUseRefr: { value: 0 },
          uScreen: { value: new THREE.Vector2(1, 1) },
          uNormals: { value: rippleNormals() },
          uWaves: { value: new THREE.Vector4(ENV.waves.height, ENV.waves.length, ENV.waves.speed, ENV.waves.fullDepth) },
        },
      }),
    [heightTex, n],
  );
  useReflection(reflect, material);
  useRefraction(reflect, material);
  useFrame((_, dt) => {
    material.uniforms.uTime.value += dt;
  });
  return (
    <mesh material={material} rotation={[-Math.PI / 2, 0, 0]} position={[0, WATER_LEVEL, 0]} renderOrder={2} userData={{ noReflect: true }}>
      {/* finely divided so the waves can move the surface (about 1.75 m per square) */}
      <planeGeometry args={[WORLD_SIZE, WORLD_SIZE, 320, 320]} />
    </mesh>
  );
}
