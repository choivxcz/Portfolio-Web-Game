import { useGLTF } from "@react-three/drei";
import { useFrame } from "@react-three/fiber";
import { useLayoutEffect, useMemo, useRef } from "react";
import * as THREE from "three";
import { ENV } from "../config";
import type { Placement } from "../scatter";
import { useWorld } from "../store";
import { modelBounds, useInstanceCulling } from "./instanceCulling";
import { addOutlineNormals, outlineMaterial } from "./outline";
import { toonRamp } from "./Vegetation";
import { withRim, withSoftness, withTranslucency } from "./toonShading";

/**
 * CC0 models (see public/models/CREDITS.md), drawn with instancing and
 * converted to toon materials so they match the rest of the world.
 */
const BASE = `${import.meta.env.BASE_URL}models/`;
export const MODELS = {
  // pines, boulders and bushes are built in Blender (tools/blender/nature.py)
  pineA: `${BASE}blender/pine-a.glb`,
  pineB: `${BASE}blender/pine-b.glb`,
  rock1: `${BASE}blender/boulder-a.glb`,
  rock2: `${BASE}blender/boulder-b.glb`,
  rock3: `${BASE}blender/boulder-c.glb`,
  bush: `${BASE}blender/bush.glb`,
  bushFlowers: `${BASE}blender/bush-flowers.glb`,
  fern: `${BASE}nature/Fern_1.gltf`,
  flowersA: `${BASE}nature/Flower_3_Group.gltf`,
  flowersB: `${BASE}nature/Flower_4_Group.gltf`,
  plant: `${BASE}nature/Plant_7_Big.gltf`,
} as const;
Object.values(MODELS).forEach((u) => useGLTF.preload(u));

/** Shared wind clock for every foliage material. */
export const wind = { value: 0 };
export function WindClock({ animate }: { animate: boolean }) {
  useFrame((_, dt) => {
    if (animate) wind.value += dt;
  });
  return null;
}

interface Part {
  geometry: THREE.BufferGeometry;
  material: THREE.Material;
  depth?: THREE.Material;
  /** Ink outline shell for solid parts (rocks, trunks, props); none for leaf cards. */
  outline?: THREE.Material;
  leafy: boolean;
}

/** Coloured line art: a darkened, cool-shifted version of the surface colour. */
function outlineFor(m: THREE.MeshToonMaterial) {
  const o = ENV.outline;
  const ink = m.color.clone().multiplyScalar(o.darken).lerp(new THREE.Color(o.tint), o.tintAmount);
  return outlineMaterial(ink);
}

/**
 * Soft painted light for buildings and stonework: the world's one light model (toonShading.ts
 * + the sky probe, SkyLight.tsx) with a wide terminator, so walls shade gradually, not in a cel step.
 */
export function painted<T extends THREE.MeshToonMaterial>(m: T): T {
  return withSoftness(m, ENV.paintedSoftness);
}

function toToon(src: THREE.MeshStandardMaterial, foliage: boolean, tint?: string): Part["material"] {
  // lamps and crystals in Blender models (material "glow") shine instead of being lit
  if (/^glow/i.test(src.name)) return new THREE.MeshBasicMaterial({ color: src.color, toneMapped: false });
  // models with baked per-piece colour (tools/blender) get the soft painted terminator, not a cel step
  if (src.vertexColors) return painted(new THREE.MeshToonMaterial({ color: src.color, vertexColors: true }));
  const leafy = foliage || src.alphaTest > 0 || /leaf|leaves|flower|pine/i.test(src.name);
  const m = new THREE.MeshToonMaterial({
    color: src.color.clone().multiply(new THREE.Color(tint ?? "#ffffff")),
    map: src.map,
    gradientMap: toonRamp,
    alphaTest: leafy ? Math.max(0.45, src.alphaTest) : 0,
    side: leafy ? THREE.DoubleSide : THREE.FrontSide,
  });
  if (src.map) src.map.anisotropy = 16; // crisp textures at grazing angles
  if (leafy) {
    withTranslucency(withRim(m));
  }
  if (/rock/i.test(src.name)) {
    // the stock rock texture is dark; lift it to the game's pale blue-grey stone
    m.color.multiply(new THREE.Color("#e4e9f2")).multiplyScalar(1.8);
  }
  if (leafy) {
    m.onBeforeCompile = (shader) => {
      shader.uniforms.uTime = wind;
      shader.vertexShader = shader.vertexShader.replace("#include <common>", "#include <common>\nuniform float uTime;").replace(
        "#include <begin_vertex>",
        `#include <begin_vertex>
#ifdef USE_INSTANCING
vec4 ip = instanceMatrix[3];
float hgt = max(transformed.y, 0.0);
transformed.x += sin(uTime * 1.3 + ip.x * 0.3 + ip.z * 0.2) * 0.03 * hgt;
transformed.z += cos(uTime * 1.0 + ip.x * 0.2) * 0.02 * hgt;
#endif`,
      );
    };
  }
  return m;
}

/**
 * Meshopt-compressed models store positions, normals and colours as packed 16/8-bit integers
 * (their scale lives on the node). Baking a transform into those would clamp it, so unpack
 * them to plain floats first. The download stays small; GPU memory is what it was uncompressed.
 */
function toFloat(g: THREE.BufferGeometry) {
  for (const [name, a] of Object.entries(g.attributes) as [string, THREE.BufferAttribute][]) {
    if (a.array instanceof Float32Array && !a.normalized) continue;
    const f = new Float32Array(a.count * a.itemSize);
    for (let i = 0; i < a.count; i++) for (let c = 0; c < a.itemSize; c++) f[i * a.itemSize + c] = a.getComponent(i, c);
    g.setAttribute(name, new THREE.BufferAttribute(f, a.itemSize));
  }
  return g;
}

/** Load a model once, bake node transforms, stand it on y=0 and convert materials. */
function useParts(url: string, height: number, tint?: string) {
  const gltf = useGLTF(url);
  return useMemo(() => {
    gltf.scene.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(gltf.scene);
    const parts: Part[] = [];
    gltf.scene.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const g = toFloat(mesh.geometry.clone());
      g.applyMatrix4(mesh.matrixWorld);
      // stand downloaded models on y = 0; models built to scale (height 0) keep their origin,
      // so a landmark's foundation can sink below the ground
      if (height) g.translate(0, -box.min.y, 0);
      const src = mesh.material as THREE.MeshStandardMaterial;
      // ivy on a soft-lit building is part of the building: no canopy normals, no wind sway
      const leafy = !src.vertexColors && (src.alphaTest > 0 || /leaf|leaves|flower/i.test(src.name));
      if (leafy) {
        // Volume normals: shade the canopy like one soft mass instead of noisy per-card facets
        g.computeBoundingBox();
        const c = new THREE.Vector3();
        g.boundingBox!.getCenter(c);
        const p = g.attributes.position;
        const n = new Float32Array(p.count * 3);
        const v = new THREE.Vector3();
        for (let i = 0; i < p.count; i++) {
          v.set(p.getX(i) - c.x, (p.getY(i) - c.y) * 1.25 + 0.15, p.getZ(i) - c.z).normalize();
          n[i * 3] = v.x;
          n[i * 3 + 1] = v.y;
          n[i * 3 + 2] = v.z;
        }
        g.setAttribute("normal", new THREE.BufferAttribute(n, 3));
      }
      const material = toToon(src, false, leafy ? tint : undefined);
      const depth = leafy && src.map ? new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: src.map, alphaTest: 0.45 }) : undefined;
      // ink lines on props only: painted buildings (vertex-coloured Blender models) have none
      const solid = !leafy && !src.vertexColors && (material as THREE.MeshToonMaterial).isMeshToonMaterial && material.alphaTest === 0;
      if (solid) addOutlineNormals(g);
      const outline = solid ? outlineFor(material as THREE.MeshToonMaterial) : undefined;
      parts.push({ geometry: g, material, depth, outline, leafy });
    });
    // height 0 keeps the model's own size (models built to scale in metres, e.g. tools/blender)
    return { parts, scale: height ? height / Math.max(0.001, box.max.y - box.min.y) : 1 };
  }, [gltf, height, tint]);
}

function InstancedPart({ part, items, scale, shadows, cull }: { part: Part; items: Placement[]; scale: number; shadows: boolean; cull: (m: THREE.InstancedMesh | null) => void }) {
  const ref = useRef<THREE.InstancedMesh>(null);
  const shell = useRef<THREE.InstancedMesh>(null);
  const outlines = useWorld((s) => s.prefs.outlines);
  const showOutline = outlines && !!part.outline;
  useLayoutEffect(() => {
    const meshes = [ref.current, shell.current].filter((x): x is THREE.InstancedMesh => !!x);
    if (!meshes.length) return;
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const up = new THREE.Vector3(0, 1, 0);
    items.forEach((p, i) => {
      q.setFromAxisAngle(up, p.ry);
      const s = p.s * scale;
      m.compose(new THREE.Vector3(p.x, p.y, p.z), q, new THREE.Vector3(s, s, s));
      for (const mesh of meshes) mesh.setMatrixAt(i, m);
    });
    for (const mesh of meshes) {
      mesh.instanceMatrix.needsUpdate = true;
      mesh.computeBoundingSphere();
    }
  }, [items, scale, showOutline]);
  const both = (r: typeof ref) => (m: THREE.InstancedMesh | null) => {
    r.current = m;
    cull(m);
  };
  return (
    <>
      {/* useInstanceCulling culls per instance; three's whole-mesh test would use a bounding
          sphere computed while the culler had hidden every instance (count 0 → empty sphere) */}
      <instancedMesh ref={both(ref)} args={[part.geometry, part.material, items.length]} castShadow={shadows} receiveShadow={shadows && !part.leafy} customDepthMaterial={part.depth} frustumCulled={false} />
      {showOutline && <instancedMesh ref={both(shell)} args={[part.geometry, part.outline, items.length]} userData={{ noReflect: true }} frustumCulled={false} />}
    </>
  );
}

export function ModelInstances({ url, items, height, shadows, tint, band }: { url: string; items: Placement[]; height: number; shadows: boolean; tint?: string; band?: [number, number] }) {
  const { parts, scale } = useParts(url, height, tint);
  const bounds = useMemo(() => modelBounds(parts.map((p) => p.geometry)), [parts]);
  const cull = useInstanceCulling(items, scale, bounds, band);
  if (!items.length) return null;
  return (
    <>
      {parts.map((p, i) => (
        <InstancedPart key={i} part={p} items={items} scale={scale} shadows={shadows} cull={cull} />
      ))}
    </>
  );
}

const split = (items: Placement[], n: number) => Array.from({ length: n }, (_, k) => items.filter((_, i) => i % n === k));

/** Pines (CC0 models); broadleaf trees are the original FluffyTrees. */
export function GltfPines({ items, shadows }: { items: Placement[]; shadows: boolean }) {
  const [a, b] = useMemo(() => split(items.filter((t) => t.variant === 3), 2), [items]);
  return (
    <>
      <ModelInstances url={MODELS.pineA} items={a} height={10} shadows={shadows} />
      <ModelInstances url={MODELS.pineB} items={b} height={11} shadows={shadows} />
    </>
  );
}

/** Small and medium boulders (the large cliff formations stay procedural). */
export function GltfRocks({ items, shadows }: { items: Placement[]; shadows: boolean }) {
  const [a, b, c] = useMemo(() => split(items.filter((r) => r.variant !== 2), 3), [items]);
  const [cliffA, cliffB] = useMemo(() => split(items.filter((r) => r.variant === 2), 2), [items]);
  return (
    <>
      <ModelInstances url={MODELS.rock3} items={cliffA} height={1.05} shadows={shadows} />
      <ModelInstances url={MODELS.rock1} items={cliffB} height={0.95} shadows={shadows} />
      <ModelInstances url={MODELS.rock1} items={a} height={1.5} shadows={shadows} />
      <ModelInstances url={MODELS.rock2} items={b} height={1.3} shadows={shadows} />
      <ModelInstances url={MODELS.rock3} items={c} height={1.7} shadows={shadows} />
    </>
  );
}

export interface PlantSet {
  bushes: Placement[];
  ferns: Placement[];
  flowers: Placement[];
}

/** Undergrowth: bushes, flowering bushes, ferns, flower clumps and leafy plants. */
export function Undergrowth({ plants, shadows }: { plants: PlantSet; shadows: boolean }) {
  const [bushA, bushB] = useMemo(() => split(plants.bushes, 2), [plants]);
  const [flA, flB, plantC] = useMemo(() => split(plants.flowers, 3), [plants]);
  return (
    <>
      <ModelInstances url={MODELS.bush} items={bushA} height={1.6} shadows={shadows} />
      <ModelInstances url={MODELS.bushFlowers} items={bushB} height={1.5} shadows={shadows} />
      <ModelInstances url={MODELS.fern} items={plants.ferns} height={0.9} shadows={false} />
      <ModelInstances url={MODELS.flowersA} items={flA} height={0.4} shadows={false} />
      <ModelInstances url={MODELS.flowersB} items={flB} height={0.42} shadows={false} />
      <ModelInstances url={MODELS.plant} items={plantC} height={0.6} shadows={false} />
    </>
  );
}
