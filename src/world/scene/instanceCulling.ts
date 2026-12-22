import { useFrame } from "@react-three/fiber";
import { useCallback, useMemo, useRef } from "react";
import * as THREE from "three";
import { ENV } from "../config";
import type { Placement } from "../scatter";
import { SUN_DIR } from "./Sky";

/**
 * Per-instance culling for instanced models. An InstancedMesh's bounds cover every copy
 * across the map, so three never skips it; this keeps only the copies that can show:
 *
 * - inside the camera's view,
 * - or close to the camera (ENV.cull.keep metres: shadows and reflections of nearby things),
 * - or whose shadow can fall into view: the bounds are also tested shifted along the sun's
 *   shadow direction, by the shadow's length (long at golden hour).
 *
 * Visible copies are packed to the front of each mesh's matrix buffer and `count` is set,
 * so the GPU draws only those. Nothing is uploaded unless the visible set changes.
 */
/** `band` = [near, far) metres from the camera: an instance outside it is hidden (LOD swaps). */
export function useInstanceCulling(items: Placement[], scale: number, bounds: THREE.Sphere, band?: [number, number]) {
  const meshes = useRef(new Set<THREE.InstancedMesh>());
  const dirty = useRef(true);
  const data = useMemo(() => {
    const matrices = new Float32Array(items.length * 16);
    const m = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const up = new THREE.Vector3(0, 1, 0);
    const spheres = items.map((p, i) => {
      const s = p.s * scale;
      q.setFromAxisAngle(up, p.ry);
      m.compose(new THREE.Vector3(p.x, p.y, p.z), q, new THREE.Vector3(s, s, s)).toArray(matrices, i * 16);
      // rotation is ignored: the radius grows by the centre's distance from the model's axis
      const off = Math.hypot(bounds.center.x, bounds.center.z);
      return new THREE.Sphere(new THREE.Vector3(p.x, p.y + bounds.center.y * s, p.z), (bounds.radius + off) * s);
    });
    dirty.current = true;
    return { matrices, spheres, visible: new Uint32Array(items.length), shown: -1 };
  }, [items, scale, bounds]);
  const tmp = useMemo(() => ({ frustum: new THREE.Frustum(), m4: new THREE.Matrix4(), s: new THREE.Sphere(), next: new Uint32Array(items.length) }), [items]);

  useFrame(({ camera }) => {
    const { frustum, m4, s, next } = tmp;
    frustum.setFromProjectionMatrix(m4.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    // shadow direction along the ground, and length per metre of height
    const flat = Math.hypot(SUN_DIR.x, SUN_DIR.z) || 1;
    const per = Math.min(flat / Math.max(SUN_DIR.y, 0.05), ENV.cull.maxShadow);
    const keep2 = ENV.cull.keep * ENV.cull.keep;
    let n = 0;
    data.spheres.forEach((sp, i) => {
      const d2 = sp.center.distanceToSquared(camera.position);
      if (band && (d2 < band[0] * band[0] || d2 >= band[1] * band[1])) return;
      let show = d2 < keep2 || frustum.intersectsSphere(sp);
      if (!show) {
        const len = sp.radius * 2 * per;
        s.center.set(sp.center.x - (SUN_DIR.x / flat) * len, sp.center.y, sp.center.z - (SUN_DIR.z / flat) * len);
        s.radius = sp.radius;
        show = frustum.intersectsSphere(s);
      }
      if (show) next[n++] = i;
    });
    let same = !dirty.current && n === data.shown;
    for (let k = 0; same && k < n; k++) same = next[k] === data.visible[k];
    if (same) return;
    data.visible.set(next.subarray(0, n));
    data.shown = n;
    dirty.current = false;
    for (const mesh of meshes.current) {
      if (!mesh.parent) {
        meshes.current.delete(mesh);
        continue;
      }
      const arr = mesh.instanceMatrix.array as Float32Array;
      for (let k = 0; k < n; k++) arr.set(data.matrices.subarray(next[k] * 16, next[k] * 16 + 16), k * 16);
      mesh.count = n;
      mesh.instanceMatrix.needsUpdate = true;
    }
  });

  /** Ref callback for each InstancedMesh drawing these items. */
  return useCallback((mesh: THREE.InstancedMesh | null) => {
    if (!mesh || meshes.current.has(mesh)) return;
    meshes.current.add(mesh);
    dirty.current = true;
  }, []);
}

/** Model-space bounding sphere around several geometries (the parts of one model). */
export function modelBounds(geometries: THREE.BufferGeometry[]) {
  const box = new THREE.Box3();
  for (const g of geometries) {
    if (!g.boundingBox) g.computeBoundingBox();
    box.union(g.boundingBox!);
  }
  return box.getBoundingSphere(new THREE.Sphere());
}
