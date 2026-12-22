import { useMemo } from "react";
import * as THREE from "three";
import { CITY_BRIDGE, ISLAND, TOWN_SCALE as S } from "../../config";
import { cityBridgeEnds } from "../../terrain";
import type { Collider } from "../../scatter";
import { withDetail } from "./detail";
import { MAT, archGeometry } from "./parts";
import { bannerTexture, clothMaterial } from "./Ornaments";
import { glassMaterial } from "./ornate";
import { ModelInstances, painted } from "../Models";
import { Sails } from "./Village";

/** One swaying cloth material for every flag and banner in the town. */
const bannerCloth = (() => {
  let m: THREE.Material | null = null;
  return () => (m ??= clothMaterial(bannerTexture()));
})();

/** A small swallowtail flag on a pole, flying out to the side. */
function Flag({ size = 1, ...props }: { size?: number; position?: [number, number, number] }) {
  return (
    <group {...props} scale={size}>
      <mesh material={MAT.woodDark} position={[0, 0.9, 0]}>
        <cylinderGeometry args={[0.04, 0.05, 1.8, 6]} />
      </mesh>
      <group position={[0, 1.4, 0]} userData={{ dynamic: true }}>
        <mesh material={bannerCloth()} position={[0.6, 0, 0]} rotation={[0, 0, -Math.PI / 2]}>
          <planeGeometry args={[0.65, 1.2, 2, 8]} />
        </mesh>
      </group>
    </group>
  );
}

/**
 * An original walled town on the lake island: a crenellated ring wall with round
 * towers and a gatehouse, half-timbered houses around a fountain plaza, a tall
 * citadel, windmills on the towers, and an arched bridge from the village plateau.
 * Walkable: across the bridge, through the gate, round the plaza and the lanes behind
 * the houses. Walls, towers and gate are modelled at WALL_R etc. and drawn at TOWN_SCALE.
 */
const WALL_R = 14.5;
const WALL_H = 4.6;
const GATE = Math.atan2(CITY_BRIDGE.to[1] - ISLAND.z, CITY_BRIDGE.to[0] - ISLAND.x);
const NORTH = -Math.PI / 2;
/** Radius of the ring of houses round the plaza (world metres, houses are not scaled). */
const HOUSE_RING = 16.5;
const ang = (a: number, b: number) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b)));
const at = (a: number, r: number): [number, number] => [Math.cos(a) * r, Math.sin(a) * r];
/** Yaw that turns local +z toward the direction (cos a, sin a). */
const face = (a: number) => Math.atan2(Math.cos(a), Math.sin(a));

// blue-grey stone, lit softly like the Blender towers (tools/blender/laketown.py STONE)
const wallMat = withDetail(painted(new THREE.MeshToonMaterial({ color: "#9a9ea6", side: THREE.DoubleSide })), "stone");

function Walls() {
  const wall = useMemo(() => {
    const gap = 0.36;
    const phiGate = Math.PI / 2 - GATE; // lathe angle: x = sin(phi), z = cos(phi)
    const pts = [
      [WALL_R - 0.7, -1],
      [WALL_R + 0.7, -1],
      [WALL_R + 0.7, WALL_H],
      [WALL_R - 0.7, WALL_H],
      [WALL_R - 0.7, -1],
    ].map(([x, y]) => new THREE.Vector2(x, y));
    return new THREE.LatheGeometry(pts, 96, phiGate + gap / 2, Math.PI * 2 - gap);
  }, []);
  const merlons = useMemo(() => {
    const out: { x: number; z: number; yaw: number }[] = [];
    const n = Math.round((2 * Math.PI * WALL_R) / 1.6);
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2;
      if (ang(a, GATE) < 0.3) continue;
      const [x, z] = at(a, WALL_R + 0.45);
      out.push({ x, z, yaw: face(a) });
    }
    return out;
  }, []);
  const towers = useMemo(() => Array.from({ length: 7 }, (_, i) => (i / 7) * Math.PI * 2 + 0.2).filter((a) => ang(a, GATE) > 0.5), []);
  const arch = useMemo(() => archGeometry(5.4, 6.4, 2.4, 3.2), []);
  // a carved band running round the outside of the wall, just below the battlements
  const band = useMemo(() => {
    const phiGate = Math.PI / 2 - GATE;
    const pts = [
      [WALL_R + 0.7, WALL_H - 0.75],
      [WALL_R + 0.92, WALL_H - 0.68],
      [WALL_R + 0.92, WALL_H - 0.42],
      [WALL_R + 0.7, WALL_H - 0.35],
    ].map(([x, y]) => new THREE.Vector2(x, y));
    return new THREE.LatheGeometry(pts, 96, phiGate + 0.2, Math.PI * 2 - 0.4);
  }, []);
  // banners hang on the outer face midway between the towers
  const banners = useMemo(() => {
    const all = Array.from({ length: 7 }, (_, i) => (i / 7) * Math.PI * 2 + 0.2 + Math.PI / 7);
    return all.filter((a) => ang(a, GATE) > 0.6);
  }, []);
  const [gx, gz] = at(GATE, WALL_R);
  return (
    <>
      <mesh geometry={wall} material={wallMat} castShadow receiveShadow />
      <mesh geometry={band} material={wallMat} />
      {merlons.map((m, i) => (
        <mesh key={`c${i}`} material={wallMat} position={[m.x * ((WALL_R + 0.95) / (WALL_R + 0.45)), WALL_H - 0.2, m.z * ((WALL_R + 0.95) / (WALL_R + 0.45))]} rotation={[0, m.yaw, 0]}>
          <boxGeometry args={[0.36, 0.45, 0.5]} />
        </mesh>
      ))}
      {merlons
        .filter((_, i) => i % 3 === 1)
        .map((m, i) => (
          <mesh key={`s${i}`} material={MAT.woodDark} position={[m.x * ((WALL_R + 0.73) / (WALL_R + 0.45)), 2.2, m.z * ((WALL_R + 0.73) / (WALL_R + 0.45))]} rotation={[0, m.yaw, 0]}>
            <boxGeometry args={[0.16, 1.1, 0.06]} />
          </mesh>
        ))}
      {banners.map((a, i) => {
        const [x, z] = at(a, WALL_R + 0.78);
        return (
          <group key={`b${i}`} position={[x, WALL_H - 1.75, z]} rotation={[0, face(a), 0]} userData={{ dynamic: true }}>
            <mesh material={MAT.woodDark} position={[0, 1.22, 0.06]}>
              <boxGeometry args={[1.5, 0.08, 0.08]} />
            </mesh>
            <mesh material={bannerCloth()} position={[0, 0, 0.1]}>
              <planeGeometry args={[1.25, 2.3, 4, 14]} />
            </mesh>
          </group>
        );
      })}
      {merlons.map((m, i) => (
        <mesh key={i} material={wallMat} position={[m.x, WALL_H + 0.45, m.z]} rotation={[0, m.yaw, 0]}>
          <boxGeometry args={[0.8, 0.9, 0.5]} />
        </mesh>
      ))}
      {towers.map((a, i) => {
        const [x, z] = at(a, WALL_R);
        return (
          <group key={i} position={[x, 0, z]}>
            {Array.from({ length: 4 }, (_, k) => {
              const ca = (k / 4) * Math.PI * 2 + a;
              return (
                <mesh key={k} material={glassMaterial()} position={[Math.cos(ca) * 2.27, 10.6, Math.sin(ca) * 2.27]} rotation={[0, face(ca), 0]}>
                  <planeGeometry args={[0.5, 1.0]} />
                </mesh>
              );
            })}
            {i % 2 === 0 ? (
              <Sails position={[Math.cos(a) * 2.6, 10.6, Math.sin(a) * 2.6]} rotation={[0, face(a), 0]} scale={0.8} />
            ) : (
              <Flag position={[0, 13.4, 0]} />
            )}
            <mesh material={MAT.glass} position={[Math.cos(a) * 1.92, 6.5, Math.sin(a) * 1.92]} rotation={[0, face(a), 0]}>
              <boxGeometry args={[0.45, 1.1, 0.08]} />
            </mesh>
            <mesh material={MAT.glass} position={[Math.cos(a) * 1.99, 3.4, Math.sin(a) * 1.99]} rotation={[0, face(a), 0]}>
              <boxGeometry args={[0.32, 0.8, 0.08]} />
            </mesh>
          </group>
        );
      })}
      {[-0.27, 0.27].map((da) => {
        const [x, z] = at(GATE + da, WALL_R);
        return (
          <group key={da} position={[x, 0, z]} rotation={[0, face(GATE), 0]}>
            <Flag position={[0, 12.6, 0]} />
            <mesh material={glassMaterial()} position={[0, 7.2, 1.95]}>
              <planeGeometry args={[0.55, 1.2]} />
            </mesh>
          </group>
        );
      })}
      <group position={[gx, -0.2, gz]} rotation={[0, face(GATE), 0]}>
        <mesh geometry={arch} material={wallMat} castShadow />
        {/* raised portcullis just under the arch, and a banner over the gate */}
        {Array.from({ length: 6 }, (_, k) => (
          <mesh key={k} material={MAT.woodDark} position={[-1.25 + k * 0.5, 4.4, 0]}>
            <boxGeometry args={[0.1, 1.6, 0.1]} />
          </mesh>
        ))}
        {[3.7, 4.4, 5.1].map((y) => (
          <mesh key={y} material={MAT.woodDark} position={[0, y, 0]}>
            <boxGeometry args={[2.9, 0.1, 0.1]} />
          </mesh>
        ))}
        <group position={[0, 5.4, 1.32]} userData={{ dynamic: true }}>
          <mesh material={MAT.woodDark} position={[0, 0.85, 0]}>
            <boxGeometry args={[2.1, 0.08, 0.08]} />
          </mesh>
          <mesh material={bannerCloth()} position={[0, -0.4, 0.04]}>
            <planeGeometry args={[1.6, 2.5, 4, 12]} />
          </mesh>
        </group>
      </group>
    </>
  );
}

/** Arched window: a stone frame with stained glass set just in front of the wall. */
function GlassWindow({ w, h, ...props }: { w: number; h: number } & { position?: [number, number, number]; rotation?: [number, number, number] }) {
  const frame = useMemo(() => archGeometry(w + 0.36, h, 0.16, w), [w, h]);
  // archGeometry: the opening's straight sides rise to h - w/2 - 0.9, then a half-circle
  const straight = h - w / 2 - 0.9;
  return (
    <group {...props}>
      <mesh geometry={frame} material={MAT.stone} position={[0, 0, 0.06]} />
      <mesh material={glassMaterial()} position={[0, straight / 2, 0.05]}>
        <planeGeometry args={[w, straight]} />
      </mesh>
      <mesh material={glassMaterial()} position={[0, straight, 0.05]}>
        <circleGeometry args={[w / 2, 16, 0, Math.PI]} />
      </mesh>
    </group>
  );
}

/**
 * The citadel at the heart of the island: a square keep with round corner turrets,
 * a stained-glass octagonal drum, a slender upper tower with a railed balcony and a
 * crowned spire, with a great hall behind it. The front faces +z (toward the plaza).
 */
function Citadel() {
  // the keep, turrets, drum, tower, spire and hall are laketown-citadel.glb (LakeTownModels)
  const K = 4.5;
  return (
    <group position={[0, 0, -4]}>
      {[-1, 1].map((s) => (
        <GlassWindow key={s} w={1.0} h={3.0} position={[s * 2.7, 2.6, K]} />
      ))}
      {[-1, 1].map((s) => (
        <GlassWindow key={`side${s}`} w={1.0} h={3.0} position={[s * K, 2.6, 0]} rotation={[0, (s * Math.PI) / 2, 0]} />
      ))}
      {[-1, 1].flatMap((sx) =>
        [-1, 1].map((sz) => (
          <group key={`${sx}${sz}`} position={[sx * K, 0, sz * K]}>
            <Flag position={[0, 18.2, 0]} size={0.8} />
            <mesh material={glassMaterial()} position={[sx * 0.97, 9.6, sz * 0.97]} rotation={[0, Math.atan2(sx, sz), 0]}>
              <planeGeometry args={[0.4, 0.9]} />
            </mesh>
          </group>
        )),
      )}
      {Array.from({ length: 8 }, (_, i) => {
        const a = (i / 8) * Math.PI * 2;
        // centre of each flat face of the octagonal drum
        const r = 3.6 * Math.cos(Math.PI / 8) + 0.02;
        return <GlassWindow key={i} w={1.1} h={4.0} position={[Math.sin(a) * r, 9.0, Math.cos(a) * r]} rotation={[0, a, 0]} />;
      })}
      {Array.from({ length: 4 }, (_, i) => {
        const a = (i / 4) * Math.PI * 2;
        return (
          <mesh key={i} material={glassMaterial()} position={[Math.sin(a) * 2.14, 22.4, Math.cos(a) * 2.14]} rotation={[0, a, 0]}>
            <planeGeometry args={[0.7, 1.6]} />
          </mesh>
        );
      })}
      <Flag position={[0, 34, 0]} size={1.6} />
      <group position={[0, 0, -K - 3]}>
        {[-1, 1].map((s) => (
          <GlassWindow key={s} w={0.9} h={3.2} position={[s * 3, 1.8, 0]} rotation={[0, (s * Math.PI) / 2, 0]} />
        ))}
      </group>
    </group>
  );
}

function Pier({ a }: { a: number }) {
  const hull = useMemo(() => {
    const g = new THREE.CylinderGeometry(0.75, 0.75, 4.2, 16, 1, false, Math.PI / 2, Math.PI);
    g.rotateX(Math.PI / 2);
    g.scale(1, 0.7, 1);
    return g;
  }, []);
  const deckY = 0.75 - ISLAND.h; // just above the water (the group sits at the island's height)
  const [x, z] = at(a, ISLAND.r * 0.93);
  return (
    <group position={[x, 0, z]} rotation={[0, face(a), 0]}>
      <mesh material={MAT.wood} position={[0, deckY, 4.5]} castShadow receiveShadow>
        <boxGeometry args={[2.2, 0.22, 10]} />
      </mesh>
      {Array.from({ length: 10 }, (_, i) => (
        <mesh key={i} material={MAT.woodDark} position={[0, deckY + 0.12, -0.3 + i]}>
          <boxGeometry args={[2.24, 0.04, 0.08]} />
        </mesh>
      ))}
      {[1.5, 4.5, 7.5, 9.4].flatMap((pz) =>
        [-1, 1].map((s) => (
          <mesh key={`${pz}${s}`} material={MAT.woodDark} position={[s * 1.15, deckY - 0.6, pz]}>
            <cylinderGeometry args={[0.13, 0.15, 2.4, 6]} />
          </mesh>
        )),
      )}
      {[3, 9].map((pz) => (
        <group key={pz} position={[1.0, deckY, pz]}>
          <mesh material={MAT.woodDark} position={[0, 0.8, 0]}>
            <cylinderGeometry args={[0.05, 0.06, 1.6, 6]} />
          </mesh>
          <mesh material={MAT.glow} position={[0, 1.75, 0]}>
            <boxGeometry args={[0.26, 0.34, 0.26]} />
          </mesh>
          <mesh material={MAT.roofRed} position={[0, 2.0, 0]}>
            <coneGeometry args={[0.22, 0.18, 4]} />
          </mesh>
        </group>
      ))}
      {/* moored boat alongside, with a mast and a cream sail */}
      <group position={[-2.3, 0.25 - ISLAND.h, 6.5]}>
        <mesh geometry={hull} material={MAT.woodDoor} castShadow />
        <mesh material={MAT.wood} position={[0, 0.02, 0]}>
          <boxGeometry args={[1.3, 0.06, 3.8]} />
        </mesh>
        <mesh material={MAT.woodDark} position={[0, 2.0, 0.3]}>
          <cylinderGeometry args={[0.05, 0.07, 4, 6]} />
        </mesh>
        <mesh material={MAT.paper} position={[0, 2.5, -0.35]}>
          <boxGeometry args={[0.06, 2.4, 1.2]} />
        </mesh>
      </group>
    </group>
  );
}

function TownBridge() {
  const [ax, az] = CITY_BRIDGE.from;
  const [bx, bz] = CITY_BRIDGE.to;
  const { a: ha, b: hb } = cityBridgeEnds;
  const len = Math.hypot(bx - ax, bz - az);
  const yaw = Math.atan2(bz - az, bx - ax);
  const pitch = Math.atan2(hb - ha, len);
  const spans = Math.max(3, Math.round(len / 5.5)); // one arch every ~5.5 m
  const deckAt = (u: number) => ha + (hb - ha) * (u / len + 0.5); // u: -len/2 … len/2
  const H = Math.max(ha, hb) + 6; // piers reach down past the lake bed
  const arch = useMemo(() => archGeometry(len / spans + 0.4, H, 3.2, len / spans - 1.6), [len, spans, H]);
  return (
    <group position={[(ax + bx) / 2, 0, (az + bz) / 2]} rotation={[0, -yaw, 0]}>
      {Array.from({ length: spans }, (_, i) => {
        const u = -len / 2 + (i + 0.5) * (len / spans);
        return <mesh key={i} geometry={arch} material={MAT.stone} position={[u, deckAt(u) - 0.25 - H, 0]} castShadow receiveShadow />;
      })}
      <group position={[0, (ha + hb) / 2, 0]} rotation={[0, 0, pitch]}>
        <mesh material={MAT.stoneWarm} position={[0, -0.05, 0]} castShadow receiveShadow>
          <boxGeometry args={[len + 1, 0.4, 3.4]} />
        </mesh>
        {[-1, 1].map((s) => (
          <mesh key={s} material={MAT.stone} position={[0, 0.5, s * 1.55]} castShadow>
            <boxGeometry args={[len + 1, 0.7, 0.3]} />
          </mesh>
        ))}
        {/* lamp posts along both railings, one over every pier */}
        {Array.from({ length: spans + 1 }, (_, i) => -len / 2 + (i * len) / spans).flatMap((x) =>
          [-1, 1].map((s) => (
            <group key={`${x}${s}`} position={[x, 0.85, s * 1.55]}>
              <mesh material={MAT.woodDark} position={[0, 0.6, 0]}>
                <cylinderGeometry args={[0.06, 0.08, 1.2, 6]} />
              </mesh>
              <mesh material={MAT.glow} position={[0, 1.35, 0]}>
                <boxGeometry args={[0.28, 0.36, 0.28]} />
              </mesh>
              <mesh material={MAT.gold} position={[0, 1.62, 0]}>
                <coneGeometry args={[0.24, 0.2, 4]} />
              </mesh>
            </group>
          )),
        )}
      </group>
    </group>
  );
}

/** Houses in a ring around the plaza, leaving the gate street and the citadel clear (drawn by Houses). */
export const LAKE_TOWN_HOUSES = (() => {
    const out: { x: number; z: number; yaw: number; roof: "red" | "blue"; w: number; d: number }[] = [];
    const n = 14;
    for (let i = 0; i < n; i++) {
      const a = (i / n) * Math.PI * 2 + 0.15;
      if (ang(a, GATE) < 0.4 || ang(a, NORTH) < 0.75) continue; // gate street; the citadel
      const [lx, lz] = at(a, HOUSE_RING);
      out.push({ x: ISLAND.x + lx, z: ISLAND.z + lz, yaw: face(a + Math.PI), roof: i % 4 === 0 ? "blue" : "red", w: 4.2, d: 4.0 });
    }
    return out;
})();

const model = (name: string) => `${import.meta.env.BASE_URL}models/blender/laketown-${name}.glb`;

/**
 * The lake town's citadel and towers, built in Blender (tools/blender/laketown.py). They
 * load inside the scene's Suspense, so they are drawn here rather than in LakeTown.
 */
export function LakeTownModels({ shadows }: { shadows: boolean }) {
  const { towers, gates } = useMemo(() => {
    const place = (a: number) => {
      const [x, z] = at(a, WALL_R * S);
      return { x: ISLAND.x + x, y: ISLAND.h, z: ISLAND.z + z, s: S, ry: 0, variant: 0 };
    };
    return {
      towers: Array.from({ length: 7 }, (_, i) => (i / 7) * Math.PI * 2 + 0.2).filter((a) => ang(a, GATE) > 0.5).map(place),
      gates: [-0.27, 0.27].map((da) => place(GATE + da)),
    };
  }, []);
  return (
    <>
      <ModelInstances url={model("citadel")} items={[{ x: ISLAND.x, y: ISLAND.h, z: ISLAND.z - 4 * S, s: S, ry: 0, variant: 0 }]} height={0} shadows={shadows} />
      <ModelInstances url={model("tower")} items={towers} height={0} shadows={shadows} />
      <ModelInstances url={model("gatetower")} items={gates} height={0} shadows={shadows} />
    </>
  );
}

export function LakeTown() {
  /** Houses in a ring around the plaza, leaving the gate street and the cathedral clear. */
  return (
    <>
      <group position={[ISLAND.x, ISLAND.h, ISLAND.z]}>
        <group scale={S}>
          <Walls />
          <Citadel />
        </group>
        <Pier a={GATE + 1.5} />
        <Pier a={GATE - 1.75} />
      </group>
      <TownBridge />
    </>
  );
}

/**
 * Collision circles for the lake town: the ring wall (open at the gate), the gate's
 * arch piers, towers, citadel, and the houses. World coordinates.
 */
export function lakeTownColliders(): Collider[] {
  const out: Collider[] = [];
  const R = WALL_R * S;
  const halfGap = 0.18; // the wall lathe's gate gap is 0.36 rad
  // r > 1.5 so the follow camera also stops at them (Explorer); centred inside the wall
  for (let d = 0; d < 2 * Math.PI * R; d += 1.5) {
    const a = d / R;
    if (ang(a, GATE) < halfGap) continue;
    const [x, z] = at(a, R + 0.45);
    out.push({ x: ISLAND.x + x, z: ISLAND.z + z, r: 1.6 });
  }
  // arch piers either side of the gate passage (opening ±1.6, piers to ±2.7 in model units)
  const t: [number, number] = [-Math.sin(GATE), Math.cos(GATE)];
  for (const side of [-1, 1]) for (const off of [2.2, 2.6]) {
    const [x, z] = at(GATE, R);
    out.push({ x: ISLAND.x + x + t[0] * side * off * S, z: ISLAND.z + z + t[1] * side * off * S, r: 0.9 });
  }
  const towers = [...Array.from({ length: 7 }, (_, i) => (i / 7) * Math.PI * 2 + 0.2).filter((a) => ang(a, GATE) > 0.5), GATE - 0.27, GATE + 0.27];
  for (const a of towers) {
    const [x, z] = at(a, R);
    out.push({ x: ISLAND.x + x, z: ISLAND.z + z, r: 2.05 * S });
  }
  // citadel: keep with corner turrets (half-width 5.2 + turrets), and the great hall behind
  const rect = (cz: number, hw: number, hd: number) => {
    for (let x = -hw; x <= hw; x += 1.2) for (const z of [cz - hd, cz + hd]) out.push({ x: ISLAND.x + x * S, z: ISLAND.z + z * S, r: 1.6 });
    for (let z = cz - hd; z <= cz + hd; z += 1.2) for (const x of [-hw, hw]) out.push({ x: ISLAND.x + x * S, z: ISLAND.z + z * S, r: 1.6 });
  };
  rect(-4, 5.2, 5.2);
  rect(-11.5, 3, 3);
  for (const h of LAKE_TOWN_HOUSES) out.push({ x: h.x, z: h.z, r: Math.max(h.w, h.d) * 0.62 });
  for (const c of out) c.cam = true;
  return out;
}
