import { useFrame } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";
import { BRIDGE } from "../../config";
import { LANTERNS, SIGNPOST, WINDMILL } from "../../layout";
import { bridgeDeck, terrainHeight } from "../../terrain";
import { Lantern, MAT, archGeometry } from "./parts";

const ground = (x: number, z: number) => terrainHeight(x, z);

/** Six turning cloth-and-timber windmill sails, facing +z from their hub. */
export function Sails(props: { position?: [number, number, number]; rotation?: [number, number, number]; scale?: number }) {
  const blades = useRef<THREE.Group>(null);
  useFrame((_, dt) => {
    if (blades.current) blades.current.rotation.z += dt * 0.45;
  });
  return (
    <group {...props}>
      <group ref={blades} userData={{ dynamic: true }}>
        <mesh material={MAT.woodDark} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.35, 0.35, 0.8, 10]} />
        </mesh>
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <group key={i} rotation={[0, 0, (i * Math.PI) / 3]}>
            <mesh material={MAT.wood} position={[0, 3.6, 0.3]} castShadow>
              <boxGeometry args={[0.22, 7, 0.12]} />
            </mesh>
            <mesh material={MAT.paper} position={[0.78, 4.4, 0.32]} rotation={[0, 0.3, 0]} castShadow>
              <boxGeometry args={[1.3, 5.4, 0.06]} />
            </mesh>
          </group>
        ))}
      </group>
    </group>
  );
}

function Windmill() {
  const { x, z, yaw } = WINDMILL;
  return (
    <group position={[x, ground(x, z) - 0.2, z]} rotation={[0, yaw, 0]}>
      <mesh material={MAT.stone} position={[0, 5, 0]} castShadow receiveShadow>
        <cylinderGeometry args={[1.7, 2.5, 10, 12]} />
      </mesh>
      <mesh material={MAT.roofRed} position={[0, 11.3, 0]} castShadow>
        <coneGeometry args={[2.4, 3, 12]} />
      </mesh>
      <mesh material={MAT.woodDark} position={[0, 1.5, 2.45]}>
        <boxGeometry args={[1.2, 2.4, 0.1]} />
      </mesh>
      <Sails position={[0, 9.6, 2.2]} />
    </group>
  );
}

function Signpost() {
  const { x, z, yaw } = SIGNPOST;
  return (
    <group position={[x, ground(x, z), z]} rotation={[0, yaw, 0]}>
      <mesh material={MAT.woodDark} position={[0, 1.6, 0]} castShadow>
        <boxGeometry args={[0.22, 3.2, 0.22]} />
      </mesh>
      {[0.6, -0.9, 2.3].map((r, i) => (
        <mesh key={i} material={MAT.wood} position={[0, 2.7 - i * 0.5, 0]} rotation={[0, r, 0]}>
          <boxGeometry args={[1.8, 0.36, 0.08]} />
        </mesh>
      ))}
    </group>
  );
}

/** Arched stone bridge whose deck follows the same curve the explorer walks on. */
function Bridge() {
  const segs = 10;
  const c = Math.cos(BRIDGE.angle);
  const s = Math.sin(BRIDGE.angle);
  const pieces = Array.from({ length: segs }, (_, i) => {
    const u = -BRIDGE.length / 2 + (i + 0.5) * (BRIDGE.length / segs);
    const x = BRIDGE.x + c * u;
    const z = BRIDGE.z + s * u;
    return { x, z, y: (bridgeDeck(x, z) ?? 2) - 0.25, u };
  });
  const arch = useMemo(() => archGeometry(BRIDGE.length * 0.85, 4.6, BRIDGE.width - 0.2, 7.5), []);
  const yaw = -BRIDGE.angle + Math.PI / 2;
  return (
    <group>
      {pieces.map((p, i) => (
        <group key={i} position={[p.x, p.y, p.z]} rotation={[0, yaw, 0]}>
          <mesh material={MAT.stoneWarm} receiveShadow castShadow>
            <boxGeometry args={[BRIDGE.width, 0.5, BRIDGE.length / segs + 0.05]} />
          </mesh>
          {[-1, 1].map((side) => (
            <mesh key={side} material={MAT.stone} position={[side * (BRIDGE.width / 2 - 0.15), 0.55, 0]} castShadow>
              <boxGeometry args={[0.3, 0.7, BRIDGE.length / segs + 0.05]} />
            </mesh>
          ))}
        </group>
      ))}
      <mesh geometry={arch} material={MAT.stone} position={[BRIDGE.x, pieces[segs / 2].y - 4.65, BRIDGE.z]} rotation={[0, -BRIDGE.angle, 0]} castShadow />
    </group>
  );
}

export function Village() {
  return (
    <>
      <Windmill />
      <Signpost />
      {LANTERNS.map((l, i) => (
        <Lantern key={i} position={[l.x, ground(l.x, l.z) - 0.1, l.z]} rotation={[0, l.yaw, 0]} />
      ))}
      <Bridge />
    </>
  );
}
