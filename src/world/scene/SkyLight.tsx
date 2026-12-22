import { useThree } from "@react-three/fiber";
import { useEffect, useMemo } from "react";
import * as THREE from "three";
import { LightProbeGenerator } from "three/examples/jsm/lights/LightProbeGenerator.js";
import { ENV, TIMES, type TimePreset } from "../config";
import { LIGHT } from "../lightState";
import { sunDirection } from "../lighting";
import { skyMaterial } from "./Sky";

/**
 * One light for the whole world, taken from the sky itself.
 *
 * The sky dome (without its sun disc) is rendered once into a small cube map and
 * reduced to a spherical-harmonics light probe. That probe is the only ambient light
 * in the scene: every built-in material (terrain, trees, buildings, props, characters)
 * gets the same sky-coloured fill, so a sunset tints them all together, and a surface
 * in shadow shows the sky's colour instead of a hand-picked one.
 *
 * Hand-written shaders (grass, mountains, water, waterfall, fountains) do their own
 * lighting, so they read the same light through two shared uniforms:
 *   uLight  the light on an up-facing sunlit surface, relative to midday. Their colours
 *           were tuned at midday, so they keep that look and follow every other time.
 *   uShade  the part of that light left in the sun's shadow (sky light only).
 */
export const SKY_LIGHT = {
  uLight: { value: new THREE.Color(1, 1, 1) },
  uShade: { value: new THREE.Color(0.6, 0.65, 0.85) },
};

const UP = new THREE.Vector3(0, 1, 0);

/** Spherical-harmonics probe of a preset's sky, the ground bounce filling the lower half. */
async function skyProbe(gl: THREE.WebGLRenderer, p: TimePreset) {
  const target = new THREE.WebGLCubeRenderTarget(32, { type: THREE.HalfFloatType });
  const scene = new THREE.Scene();
  const sky = skyMaterial({ ...p.sky, bottom: p.ground }, sunDirection(p), 0);
  const dome = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), sky);
  scene.add(dome);
  new THREE.CubeCamera(0.1, 100, target).update(gl, scene);
  const probe = await LightProbeGenerator.fromCubeRenderTarget(gl, target);
  target.dispose();
  dome.geometry.dispose();
  sky.dispose();
  probe.intensity = p.skyLight * ENV.skyLight;
  // the dome's zenith blue is saturated paint; real skylight is paler
  for (const c of probe.sh.coefficients) {
    const l = c.x * 0.2126 + c.y * 0.7152 + c.z * 0.0722;
    c.set(l, l, l).lerp(c.clone(), ENV.skyLightSaturation);
  }
  return probe;
}

/** Light (sun + sky, Lambert-weighted like three's own materials) on an up-facing surface. */
function upLight(p: TimePreset, probe: THREE.LightProbe) {
  const v = probe.sh.getIrradianceAt(UP, new THREE.Vector3()).multiplyScalar(probe.intensity / Math.PI);
  const sky = new THREE.Color(v.x, v.y, v.z);
  const sun = new THREE.Color(p.sunColor).multiplyScalar(p.sunIntensity / Math.PI);
  return { sky, total: sky.clone().add(sun) };
}

/**
 * Adds the sky probe for the current time of day and fills the shared uniforms.
 * The scene remounts on every time-of-day change, so this runs once per change
 * (a few milliseconds: two 32 px cube renders read back from the GPU).
 */
export function SkyLight() {
  const gl = useThree((s) => s.gl);
  const probe = useMemo(() => new THREE.LightProbe(), []);
  useEffect(() => {
    let live = true;
    (async () => {
      const now = await skyProbe(gl, LIGHT.p);
      const noonProbe = LIGHT.id === "day" ? now : await skyProbe(gl, TIMES.day);
      if (!live) return;
      probe.copy(now);
      const light = upLight(LIGHT.p, now);
      const noon = upLight(TIMES.day, noonProbe).total;
      SKY_LIGHT.uLight.value.setRGB(light.total.r / noon.r, light.total.g / noon.g, light.total.b / noon.b);
      SKY_LIGHT.uShade.value.setRGB(light.sky.r / light.total.r, light.sky.g / light.total.g, light.sky.b / light.total.b);
    })();
    return () => {
      live = false;
    };
  }, [gl, probe]);
  return <primitive object={probe} />;
}
