# Visual upgrade report: Master Directive V2, phases 0–10

Date: 2026-12-23. Test machine: Intel UHD integrated GPU, Chrome (ANGLE / D3D11), 1600×900.
All fps numbers below were measured at a fixed render resolution (`?fixedres`), over 240 uncapped frames per view.
On this machine, two runs of the same build can differ by about ±10%.
Before/after screenshots are in `production/qa/evidence/phase*-*.jpg`.

## 1. Summary of changes
| Phase | Result |
|---|---|
| 0 Baseline | Profiling harness that counts draw calls and triangles per pass, plus a baseline for each quality level and time of day |
| 1 Unified lighting | One sky light probe (built from the sky) lights everything. Hand-written shaders share `uLight` and `uShade`. Removed the `softLit` fill-light hack and the separate tint per object group |
| 2 Sky and clouds | Shader cumulus, cirrus and horizon banks baked into a cloud map. Drifting cloud shadows on every lit surface. Stars hidden behind clouds |
| 3 Colour grading | 32³ 3D LUT (`LUT3DEffect`), with a separate grade for each time of day |
| 4 Shadows | A second, coarse "far cascade" shadow map (2048, about 220 m) beyond the sharp near map. High only |
| 5 Blender assets | Fixed white vertex colours on export. Baked AO into vertex colours |
| 6 Vegetation | Grass culled per cell and thinned with distance (in the performance pass). Grass kept out of the cobbled plazas |
| 7 Atmosphere | Light scattered forward through the haze toward the sun (Henyey-Greenstein lobe), shared by the land fog and the mountain haze |
| 8 Optimisation | Grass cells, culling of off-screen instances, water reflection skipped when no water is visible, adaptive resolution, meshopt model compression |
| 9/10 Polish and regression | All quality levels run with no new errors, and the production build passes |

## 2. Files modified
`src/world/World.tsx`, `config.ts`, `lighting.ts`, `terrain.ts`, `scene/Sky.tsx`, `toonShading.ts`, `Models.tsx`, `Grass.tsx`, `Mountains.tsx`, `Water.tsx`, `Waterfall.tsx`, `Effects.tsx`, `FluffyTrees.tsx`, `PostFX.tsx`, `atmosphere.ts`, `structures/Fountain.tsx`, `structures/LakeTown.tsx`, `tools/blender/kit.py`, `townhouse.py`, `laketown.py`, `landmarks.py`, and every `.glb` in `public/models/`.

## 3. Files created
`src/world/scene/SkyLight.tsx`, `clouds.ts`, `grade.ts`, `instanceCulling.ts`.

## 4. Rendering architecture improvements
- **Before:** each frame mixed three lighting models: a cel shader, separate hand-written shaders, and standard materials with an artificial fill light.
- **Now:** a single sky-derived light probe is the only ambient light. Every hand-written shader takes the same two shared values: light relative to midday, and the share of light left in shadow. Materials still keep their own looks (grass transmission, water Fresnel, soft painted buildings), but they all respond to the same light.

## 5. Lighting improvements
- **Shadowed sides** get only sky light. That's why shadows now turn warm at sunset and blue at night, everywhere at once.
- **`softLit` removed:** buildings now use the shared cel shading with a softer light-to-shade transition.
- **Foliage:** removed the glow that made leaves light themselves.

## 6. Cloud and atmosphere improvements
**Before:** about 20 flat sprites that ignored the sun.

**Now, the clouds:**
- One noise field, the same one the shadows use, so a shadow sits under its cloud.
- Domain-warped FBM with "billow" folding for cauliflower edges.
- Self-shadowing from a sample taken toward the sun, plus a silver lining near the sun.
- A cirrus layer high above.
- Cumulus banks along the horizon with rounded lobes.

**How it runs:**
- The cumulus and cirrus fields are drawn into a 512² texture every 4 frames, so the sky does two texture lookups per pixel.
- Ground cloud shadows use a cheaper two-octave version of the same field.

**Haze:** adds a forward-scattering glow toward the sun.

## 7. LUT implementation
- `grade.ts` bakes the grade into a 32³ table (vibrance, shadow and highlight tints split by brightness, an S-curve).
- `LUT3DEffect` applies it with tetrahedral interpolation, after Neutral tone mapping.
- **Colour space:** sRGB in and out of the LUT. postprocessing tracks the conversions, so there is no double tone mapping.
- **Checks:**
  - A self-check confirms neutral settings return the input exactly (maximum error 0).
  - The midday LUT reproduces the old shader's look (mean brightness identical).
- A `.cube` file from a grading tool can replace the generated table.

## 8. Shadow system improvements
- **Before:** shadows ended about 58 m from the player.
- **Far cascade:** a second shadow-only directional light covers about 220 m at 2048². It is redrawn every 10 frames. The toon shader and grass blend into it past the near map's edge (`cascadeShadow`).
- **Cost:** about 9% on this GPU, even after switching its lookup from PCSS to 4 plain taps and redrawing it less often. So it is **High only**.

## 9. Blender asset improvements
- **Export bug:** since the houses were first built, Blender 5's glTF exporter had been writing **plain white** vertex colours, because `render_color_index` was unset. The per-piece shade variation and grime never reached the game. Fixed in `kit.use_colors`.
- **Baked AO:** `kit.bake_ao` (Cycles) bakes occlusion into the vertex colours. Each mesh is then rescaled so open faces keep the material colour.
- **Result:** roof tiles and stones vary in tone, and eaves and wall bases are grounded. Buildings are about 10% darker on average, which is the occlusion. Runtime cost is zero.

## 10. Vegetation improvements
- **Grass:**
  - Split into 6×6 cells that are skipped when off screen.
  - Thinned with distance, with 2-segment blades beyond 22 m.
  - Lit by the shared sky light, with a small light lift in shade.
  - Kept out of the plazas.
- **Instanced trees and props:** off-screen instances are dropped, except ones whose shadows reach the view.
- **Tried and reverted:** alpha-to-coverage on leaves. It made the canopies visibly thinner.

## 11. Water improvements
- The reflection pass is skipped when no water is in view, and otherwise redrawn every 2nd frame.
- The water glint respects cloud shadows.
- **Not done:** refraction, depth-based colour and normal maps (see section 18).

## 12. LOD implementation
Distance levels exist for grass (density and blade segments). The other LOD work is per-instance culling. **There are no mesh LODs for houses or trees yet.**

## 13. Model compression results
- **meshopt** via `@gltf-transform/cli meshopt`: 12.6 MB → 4.4 MB on disk (houses 3.2 MB → 0.85 MB each).
- The loader now unpacks the compressed vertex data to floats before baking transforms (`Models.tsx toFloat`). Without that, the houses disappeared.
- Load time in the harness: Medium 14.4 → 11.4 s, Low 15.4 → 10.9 s.

## 14. Performance measurements (Phase 0 baseline → final)
| Quality / time | fps (5 views or 2) | Triangles per frame | Draw calls |
|---|---|---|---|
| High day | 14.9 / 14.9 / 15.0 / 14.4 / 12.2 → 11.1 / 12.9 / 14.5 / 12.3 / 12.5 | 7.4M → 4.2–4.5M | 1035–1296 → 902–1095 |
| High golden | 10.3 / 11.6 → 9.8 / 11.9 | 7.6M → 4.2–4.7M | |
| High night | 13.9 / 14.8 → 12.0 / 13.7 | 7.1M → 4.2M | |
| Medium day | 16.5 / 18.2 / 16.8 / 15.7 / 15.5 → 19.7 / 19.9 / 17.8 / 20.2 / 20.1 | 4.3M → 3.1M | 680–770 → 703–811 |
| Low day | 57.9 / 62.0 / 66.1 / 59.1 / 55.2 → 58.0 / 65.9 / 73.6 / 64.7 / 66.7 | 2.1M → 1.8M | 395–568 → 443–625 |

How to read this:
- **Medium and Low** are faster than at the start.
- **High at fixed resolution** is about 5–15% slower than the baseline, despite 40% fewer triangles. Measured causes: the far cascade (about 9%) and run-to-run noise.
- **With adaptive resolution** (the default), High settled at about 24–26 fps in the performance pass.
- **What costs most** on this GPU is post-processing. Turning it all off doubles fps (N8AO is the biggest part).

## 15. Build and TypeScript
`npx tsc --noEmit` passes, and `npm run build` passes. The only warning is the existing large-chunk warning.

## 16. Browser rendering validation
- Every phase was rendered in Chrome at day, golden hour and night, from 5 viewpoints.
- No new console errors. The X4000 (drei PCSS) and X3595 (Medium) shader warnings were already there at the baseline.
- Before/after composites are kept for each phase.
- One problem caught this way: the first compression attempt broke the scene, and it was fixed before going further.

## 17. Remaining limitations
- **Not tested on phones or on any GPU besides the Intel UHD.**
- High at fixed resolution is below the baseline (section 14).
- Cloud shadows are large and soft. Clouds are bigger than the view, so a passing cloud dims the whole scene rather than casting distinct patches.
- No GTAO (N8AO kept, as decided). Only townhouses have an LOD; other buildings are single-detail.
- Water refraction shows only the terrain (lake bed), not props or characters under the surface, and runs on High only.
- At night the player character is lit by the moon like everything else, so it reads darker than before.
- Any re-exported Blender model must be compressed again (the command is in `kit.export`'s docstring).

## 18. Recommended next improvements
1. **Post-processing cost on High:** N8AO at a lower sample count or quarter resolution, and MSAA 2 instead of 4. In the ablations these gave +30–40% fps.
2. **Fog constants as uniforms:** this would stop shader recompiles when the time of day changes.

## Addendum (2026-12-23): follow-up items

| Item | What was done | Measured (High, day, fixed res, Intel UHD) | Evidence |
|---|---|---|---|
| **House LOD** | `townhouse.py --lod` builds `townhouse-{red,blue}-lod.glb`: one tile-coloured slab per roof slope, no stone-by-stone walls, no ivy (316 KB vs ~1.5 MB). `useInstanceCulling` takes a distance `band`; each house draws the full model under `ENV.houseLod` (55 m) and the LOD past it, never both. | Triangles 4.44M → 3.75M (spawn), 4.25M → 3.48M (village), 4.21M → 3.38M (lake town). fps unchanged within noise (this GPU is limited by post-processing). | `next-2026-12-23-houselod-spawn-vista.png` (far houses look the same as before) |
| **Water normals + refraction** | Tiling ripple normal texture, two scrolling layers. On High, a half-resolution render of the terrain only (layer 5) below the water plane, distorted by the normals and tinted by depth. Skipped when no water is on screen. | fps: spawn 11.1 → 12.4, lake town 14.5 → 12.9: within the ±10% noise band; no new console errors. | `next-2026-12-23-water-{before,after}-laketown.png` |
| **Characters on shared lighting** | The avatar's built-in emissive fill is removed; the sky light probe lights its shaded side like every other toon material. | No measurable cost (one material change). | `next-2026-12-23-character-{day,night}.png` |

Build: `tsc --noEmit` and `npm run build` pass. Still untested: phones and any GPU other than the Intel UHD.
