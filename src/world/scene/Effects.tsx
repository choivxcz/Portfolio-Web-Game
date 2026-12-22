import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";
import { rng } from "../../utils/random";
import { ISLAND, WATER_LEVEL } from "../config";
import { createNoise, fbm } from "../noise";
import { terrainHeight } from "../terrain";
import { softLit } from "./Models";

/* ───────────────────────── procedural cobbles: colour, height and a round alpha mask */

const COBBLE_PX = 512;

/** Draws one set of cobbles twice, as a colour map and as a height map (bright = raised). */
const cobbleMaps = (() => {
  let maps: { color: THREE.CanvasTexture; height: THREE.CanvasTexture; mask: THREE.CanvasTexture } | null = null;
  return () => {
    if (maps) return maps;
    const make = () => {
      const c = document.createElement("canvas");
      c.width = c.height = COBBLE_PX;
      return [c, c.getContext("2d")!] as const;
    };
    const [colC, col] = make();
    const [hC, h] = make();
    col.fillStyle = "#6f6a62"; // mortar
    col.fillRect(0, 0, COBBLE_PX, COBBLE_PX);
    h.fillStyle = "#000";
    h.fillRect(0, 0, COBBLE_PX, COBBLE_PX);
    const r = rng(19);
    const cell = 32;
    for (let gy = 0; gy < COBBLE_PX / cell; gy++) {
      for (let gx = 0; gx < COBBLE_PX / cell; gx++) {
        const x = (gx + 0.5 + (gy % 2) * 0.5) * cell + (r() - 0.5) * 6;
        const y = (gy + 0.5) * cell + (r() - 0.5) * 6;
        const rx = cell * (0.4 + r() * 0.08);
        const ry = cell * (0.36 + r() * 0.08);
        const tone = 150 + Math.floor(r() * 50);
        col.fillStyle = `rgb(${tone},${tone - 6},${tone - 14})`;
        col.beginPath();
        col.ellipse(x, y, rx, ry, r() * Math.PI, 0, Math.PI * 2);
        col.fill();
        // domed: brightest in the middle of each stone, falling off to the mortar
        const g = h.createRadialGradient(x, y, 0, x, y, Math.max(rx, ry));
        g.addColorStop(0, "#fff");
        g.addColorStop(0.75, "#999");
        g.addColorStop(1, "#222");
        h.fillStyle = g;
        h.beginPath();
        h.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
        h.fill();
      }
    }
    const [mC, m] = make();
    const edge = m.createRadialGradient(COBBLE_PX / 2, COBBLE_PX / 2, COBBLE_PX * 0.38, COBBLE_PX / 2, COBBLE_PX / 2, COBBLE_PX / 2);
    edge.addColorStop(0, "#fff");
    edge.addColorStop(1, "#000");
    m.fillStyle = edge;
    m.fillRect(0, 0, COBBLE_PX, COBBLE_PX);
    const tex = (c: HTMLCanvasElement, srgb: boolean) => {
      const t = new THREE.CanvasTexture(c);
      t.wrapS = t.wrapT = THREE.RepeatWrapping;
      if (srgb) t.colorSpace = THREE.SRGBColorSpace;
      return t;
    };
    maps = { color: tex(colC, true), height: tex(hC, false), mask: tex(mC, false) };
    for (const t of [maps.color, maps.height]) t.repeat.set(3, 3);
    return maps;
  };
})();

/**
 * A round cobbled plaza: a dense grid laid onto the terrain, its stones raised by
 * displacement mapping from a procedural height map, its ragged rim cut by an alpha mask.
 */
export function CobblePlaza({ x, z, radius = 5.5 }: { x: number; z: number; radius?: number }) {
  const { geometry, material, y } = useMemo(() => {
    const maps = cobbleMaps();
    const y0 = terrainHeight(x, z);
    const g = new THREE.PlaneGeometry(radius * 2, radius * 2, 140, 140);
    g.rotateX(-Math.PI / 2);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) p.setY(i, terrainHeight(x + p.getX(i), z + p.getZ(i)) - y0 + 0.03);
    g.computeVertexNormals();
    const m = softLit(
      new THREE.MeshStandardMaterial({
        map: maps.color,
        displacementMap: maps.height,
        displacementScale: 0.09,
        bumpMap: maps.height,
        bumpScale: 0.25,
        alphaMap: maps.mask,
        alphaTest: 0.5,
        roughness: 0.9,
      }),
    );
    m.emissive.set("#4a463f"); // softLit reads the white base colour; stone needs a darker lift
    return { geometry: g, material: m, y: y0 };
  }, [x, z, radius]);
  return <mesh geometry={geometry} material={material} position={[x, y, z]} receiveShadow />;
}

/* ───────────────────────── flow map: petals drifting round the lake */

const FLOW_N = 64;
const FLOW_SPAN = 140; // metres covered by the flow map, centred on the island
const PETALS = 700;

/**
 * The lake's flow map: a 64×64 RG texture of current directions. Curl noise keeps the
 * flow swirling without sinks, and a steady current circles the island.
 */
export function lakeFlowMap() {
  const noise = createNoise(41);
  const data = new Float32Array(FLOW_N * FLOW_N * 4);
  const psi = (x: number, z: number) => fbm(noise, x * 0.025, z * 0.025, 3) * 18;
  for (let j = 0; j < FLOW_N; j++) {
    for (let i = 0; i < FLOW_N; i++) {
      const x = ISLAND.x + (i / (FLOW_N - 1) - 0.5) * FLOW_SPAN;
      const z = ISLAND.z + (j / (FLOW_N - 1) - 0.5) * FLOW_SPAN;
      const e = 0.5;
      let u = (psi(x, z + e) - psi(x, z - e)) / (2 * e);
      let v = -(psi(x + e, z) - psi(x - e, z)) / (2 * e);
      const dx = x - ISLAND.x;
      const dz = z - ISLAND.z;
      const d = Math.hypot(dx, dz) || 1;
      u += (-dz / d) * 0.35;
      v += (dx / d) * 0.35;
      const k = (j * FLOW_N + i) * 4;
      data[k] = u;
      data[k + 1] = v;
    }
  }
  const tex = new THREE.DataTexture(data, FLOW_N, FLOW_N, THREE.RGBAFormat, THREE.FloatType);
  tex.needsUpdate = true;
  return tex;
}

/** Bilinear read of the flow map at a world position (x, z), in metres per second. */
export function sampleFlow(flow: THREE.DataTexture, x: number, z: number, out: { u: number; v: number }) {
  const d = flow.image.data as Float32Array;
  const fx = THREE.MathUtils.clamp(((x - ISLAND.x) / FLOW_SPAN + 0.5) * (FLOW_N - 1), 0, FLOW_N - 1.001);
  const fz = THREE.MathUtils.clamp(((z - ISLAND.z) / FLOW_SPAN + 0.5) * (FLOW_N - 1), 0, FLOW_N - 1.001);
  const i = Math.floor(fx);
  const j = Math.floor(fz);
  const tx = fx - i;
  const tz = fz - j;
  const at = (ii: number, jj: number, c: number) => d[(jj * FLOW_N + ii) * 4 + c];
  for (const c of [0, 1]) {
    const val = THREE.MathUtils.lerp(THREE.MathUtils.lerp(at(i, j, c), at(i + 1, j, c), tx), THREE.MathUtils.lerp(at(i, j + 1, c), at(i + 1, j + 1, c), tx), tz);
    if (c === 0) out.u = val;
    else out.v = val;
  }
  return out;
}

const onLake = (x: number, z: number) => terrainHeight(x, z) < WATER_LEVEL - 0.4 && Math.hypot(x - ISLAND.x, z - ISLAND.z) > ISLAND.r + 1;

/** A round petal sprite, cut out by alpha test. */
function petalSprite() {
  const c = document.createElement("canvas");
  c.width = c.height = 32;
  const g = c.getContext("2d")!;
  const grad = g.createRadialGradient(16, 16, 2, 16, 16, 15);
  grad.addColorStop(0, "#fff");
  grad.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = grad;
  g.beginPath();
  g.ellipse(16, 16, 15, 10, 0.6, 0, Math.PI * 2);
  g.fill();
  return new THREE.CanvasTexture(c);
}

/** Petals floating on the lake, carried along the flow map; ones that drift ashore respawn. */
export function FlowParticles({ animate }: { animate: boolean }) {
  const ref = useRef<THREE.Points>(null);
  const { geometry, material, flow, spawn } = useMemo(() => {
    const flow = lakeFlowMap();
    const r = rng(53);
    const spawn = (pos: Float32Array, k: number) => {
      for (let tries = 0; tries < 40; tries++) {
        const x = ISLAND.x + (r() - 0.5) * FLOW_SPAN;
        const z = ISLAND.z + (r() - 0.5) * FLOW_SPAN;
        if (onLake(x, z)) {
          pos[k * 3] = x;
          pos[k * 3 + 1] = WATER_LEVEL + 0.06;
          pos[k * 3 + 2] = z;
          return;
        }
      }
      pos[k * 3 + 1] = -100; // no water found: park it out of sight
    };
    const pos = new Float32Array(PETALS * 3);
    const col = new Float32Array(PETALS * 3);
    const tones = [new THREE.Color("#fff3f6"), new THREE.Color("#f7b8cf"), new THREE.Color("#ffe7a8")];
    for (let k = 0; k < PETALS; k++) {
      spawn(pos, k);
      tones[k % 3].toArray(col, k * 3);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geometry.setAttribute("color", new THREE.BufferAttribute(col, 3));
    const material = new THREE.PointsMaterial({ size: 0.45, vertexColors: true, alphaMap: petalSprite(), alphaTest: 0.4, transparent: false, depthWrite: true });
    return { geometry, material, flow, spawn };
  }, []);
  const v = useMemo(() => ({ u: 0, v: 0 }), []);
  useFrame((_, dt) => {
    if (!animate || !ref.current) return;
    const step = Math.min(dt, 0.05) * 1.6;
    const pos = geometry.attributes.position.array as Float32Array;
    for (let k = 0; k < PETALS; k++) {
      const x = pos[k * 3];
      const z = pos[k * 3 + 2];
      sampleFlow(flow, x, z, v);
      const nx = x + v.u * step;
      const nz = z + v.v * step;
      if (onLake(nx, nz)) {
        pos[k * 3] = nx;
        pos[k * 3 + 2] = nz;
      } else spawn(pos, k);
    }
    geometry.attributes.position.needsUpdate = true;
  });
  return <points ref={ref} geometry={geometry} material={material} frustumCulled={false} userData={{ noReflect: true }} />;
}
