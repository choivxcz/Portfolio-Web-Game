import { useMemo } from "react";
import { HOUSES } from "../../layout";
import { terrainHeight } from "../../terrain";
import { ENV } from "../../config";
import { ModelInstances } from "../Models";
import { LAKE_TOWN_HOUSES } from "./LakeTown";

/**
 * Every townhouse in the village and the lake town, drawn as instances of two models
 * built in Blender (tools/blender/townhouse.py → public/models/blender/). The models are
 * 6 m wide in metres; each house is scaled to its footprint width. The front faces +z.
 * Past ENV.houseLod metres each house swaps to its `-lod` model (plain roof and walls, ~1/5 the size).
 */
const url = (name: string) => `${import.meta.env.BASE_URL}models/blender/${name}.glb`;
const MODEL_WIDTH = 6;

export function Houses({ shadows }: { shadows: boolean }) {
  const groups = useMemo(() => {
    const items = { red: [] as Parameters<typeof ModelInstances>[0]["items"], blue: [] as Parameters<typeof ModelInstances>[0]["items"] };
    for (const h of [...HOUSES, ...LAKE_TOWN_HOUSES]) {
      items[h.roof].push({ x: h.x, y: terrainHeight(h.x, h.z) - 0.2, z: h.z, s: h.w / MODEL_WIDTH, ry: h.yaw, variant: 0 });
    }
    return items;
  }, []);
  return (
    <>
      {(["red", "blue"] as const).map((c) => (
        <group key={c}>
          <ModelInstances url={url(`townhouse-${c}`)} items={groups[c]} height={0} shadows={shadows} band={[0, ENV.houseLod]} />
          <ModelInstances url={url(`townhouse-${c}-lod`)} items={groups[c]} height={0} shadows={shadows} band={[ENV.houseLod, Infinity]} />
        </group>
      ))}
    </>
  );
}
