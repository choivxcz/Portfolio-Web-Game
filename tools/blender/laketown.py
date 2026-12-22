"""
Builds the lake town's citadel and its wall and gate towers in Blender.

Run (from the repo root):
  blender -b --factory-startup --python tools/blender/laketown.py -- public/models/blender [--preview]

Writes:
- laketown-citadel.glb  the keep, corner turrets, stained-glass drum, upper tower, spire and
                        great hall, in the citadel's own frame (the game places it 4 m north
                        of the island centre, front toward the plaza, +z);
- laketown-tower.glb    a wall tower (round, with a corbelled upper storey and a battlemented top);
- laketown-gatetower.glb one of the two round towers beside the gate.
All are blue-grey stone with per-piece colour baked in, so the game lights them softly.
The towers are round, so the game can place them without turning them. Stained glass, flags
and banners stay in the game's code (src/world/scene/structures/LakeTown.tsx).
Coordinates are in the game's frame through the g* helpers, as in landmarks.py.
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import cyl, export, palette, preview, reset, sphere, tiled_cone, tiled_slope, tint_all, torus, box, pediment  # noqa: E402

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
PREVIEW = "--preview" in sys.argv
STONE = {"wall": "#9a9ea6", "stone": "#8d9199", "stone_warm": "#a3a29c", "stone_dark": "#6f737a"}
TINT = {"wall": (0.06, 0.18), "stone": (0.1, 0.1), "stone_warm": (0.08, 0.1), "stone_dark": (0.1, 0.0), "roof_teal": (0.1, 0.0), "roof_red": (0.12, 0.0)}
rng = random.Random(5)


def G(x, y, z):
    return (x, -z, y)


def gbox(size, pos, mat, bevel=0.04, ry=0.0):
    sx, sy, sz = size
    return box((sx, sz, sy), G(*pos), mat, bevel=bevel, rot=(0, 0, ry))


def gcyl(r, h, pos, mat, verts=24, r2=None, bevel=0.0):
    return cyl(r, h, G(*pos), mat, verts=verts, r2=r2, bevel=bevel)


def gring(R, r, pos, mat, seg=48):
    return torus(R, r, G(*pos), mat, seg=seg)


def corbels(r, y, count, mat, size=(0.45, 0.5, 0.3)):
    """A ring of corbels sticking out under an overhang."""
    for k in range(count):
        a = k / count * math.tau
        gbox(size, (math.cos(a) * r, y, math.sin(a) * r), mat, bevel=0.03, ry=a)


def battlements(r, y, count, mat, size=(0.7, 0.7, 0.4)):
    """Merlons round a circular parapet."""
    for k in range(count):
        a = k / count * math.tau
        gbox(size, (math.cos(a) * r, y, math.sin(a) * r), mat, bevel=0.04, ry=math.pi / 2 - a)


def save(name, cam, target):
    tint_all(TINT, rng)
    export(os.path.join(OUT, f"{name}.glb"), ao=0.45, export_vertex_color="ACTIVE", export_texcoords=False)
    if PREVIEW:
        preview(os.path.join(OUT, f"{name}-preview.png"), G(*cam), G(*target))


def tower():
    reset()
    m = palette(**STONE)
    gcyl(2.0, 9.8, (0, 4.4, 0), m["wall"], verts=24, r2=1.8)
    gcyl(2.02, 0.28, (0, 5.2, 0), m["stone_warm"], verts=24, bevel=0.03)
    gring(2.1, 0.07, (0, 9.18, 0), m["gold"], seg=32)
    corbels(1.95, 9.05, 16, m["stone_dark"])
    gcyl(2.15, 2.6, (0, 10.5, 0), m["wall"], verts=28, r2=2.3)
    gcyl(2.3, 0.35, (0, 11.95, 0), m["stone_dark"], verts=28, r2=2.45)
    battlements(2.3, 12.5, 14, m["wall"], size=(0.6, 0.75, 0.35))
    save("laketown-tower", (-9, 9, 11), (0, 9, 0))


def gatetower():
    reset()
    m = palette(**STONE)
    gcyl(2.05, 11, (0, 5, 0), m["wall"], verts=24, r2=1.85)
    for y in (2.5, 6.0):
        gring(2.0 - (y - 2.5) * 0.02, 0.07, (0, y, 0), m["stone_warm"], seg=32)
    corbels(1.95, 10.3, 16, m["stone_dark"])
    gcyl(1.9, 0.6, (0, 10.7, 0), m["stone_warm"], verts=28, r2=2.15)
    battlements(2.1, 11.25, 12, m["wall"], size=(0.45, 0.6, 0.35))
    gring(2.12, 0.07, (0, 11.05, 0), m["gold"], seg=40)
    gcyl(1.95, 0.2, (0, 10.95, 0), m["stone_dark"], verts=28)  # walk on top
    save("laketown-gatetower", (-9, 9, 11), (0, 9, 0))


def citadel():
    reset()
    m = palette(**STONE)
    K = 4.5  # half-width of the keep
    gbox((K * 2 + 1.4, 0.6, K * 2 + 1.4), (0, 0.3, 0), m["stone_dark"], bevel=0.06)
    gbox((K * 2, 7.6, K * 2), (0, 4.1, 0), m["wall"], bevel=0.05)
    # corner quoins up the keep
    for sx in (-1, 1):
        for sz in (-1, 1):
            for k in range(6):
                big = k % 2 == 0
                gbox((0.7 if big else 0.55, 0.55, 0.55 if big else 0.7), (sx * K, 1.0 + k * 1.15, sz * K), m["stone_warm"], bevel=0.05)
    # corbel table and battlements on the keep roof
    for s in (-1, 1):
        for i in range(12):
            t = -K + 0.4 + i * (K * 2 - 0.8) / 11
            gbox((0.3, 0.35, 0.3), (t, 7.75, s * (K + 0.12)), m["stone_dark"], bevel=0.02)
            gbox((0.3, 0.35, 0.3), (s * (K + 0.12), 7.75, t), m["stone_dark"], bevel=0.02)
    gbox((K * 2 + 0.5, 0.5, K * 2 + 0.5), (0, 8.05, 0), m["stone_warm"], bevel=0.04)
    for s in (-1, 1):
        for i in range(6):
            t = -K + 0.75 + i * (K * 2 - 1.5) / 5
            gbox((0.7, 0.7, 0.4), (t, 8.65, s * (K + 0.05)), m["wall"], bevel=0.04)
            gbox((0.4, 0.7, 0.7), (s * (K + 0.05), 8.65, t), m["wall"], bevel=0.04)
    # grand doorway with steps
    frame = gbox((3.2, 4.6, 0.6), (0, 2.9, K + 0.05), m["stone"], bevel=0.05)
    from kit import arch_cutter, cut, finish

    cut(frame, arch_cutter(2.0, 3.3, 2.0, G(0, 0.6, K + 0.05)))
    finish(arch_cutter(2.0, 3.3, 0.1, G(0, 0.6, K - 0.02)), m["door"])
    gring(0.5, 0.06, (0, 4.75, K + 0.4), m["gold"], seg=20)
    for i in range(3):
        gbox((4.4, 0.3, 0.9), (0, i * 0.25 - 0.15, K + 1.2 + (2 - i) * 0.45), m["stone_warm"], bevel=0.04)
    # corner turrets with tiled cones
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * K, sz * K
            gcyl(1.45, 12.4, (x, 6.2, z), m["wall"], verts=24, r2=1.3)
            corbels(1.35, 11.9, 12, m["stone_dark"], size=(0.32, 0.35, 0.25))
            gring(1.38, 0.06, (x, 12.45, z), m["gold"], seg=32)
            tiled_cone(1.7, 5.0, G(x, 12.5, z), m["roof_teal"], rows=7, verts=24)
            gcyl(0.1, 0.8, (x, 17.85, z), m["gold"], verts=8, r2=0.0)
    # octagonal drum (its tall stained-glass windows are the game's)
    gcyl(3.7, 6.6, (0, 11.6, 0), m["wall"], verts=8, r2=3.5)
    for y in (8.6, 14.6):
        gcyl(3.78 - (y - 8.6) * 0.033, 0.25, (0, y, 0), m["stone_warm"], verts=8, bevel=0.03)
    gcyl(3.6, 0.5, (0, 15.1, 0), m["stone_warm"], verts=8, r2=3.95, bevel=0.03)
    gring(3.92, 0.08, (0, 15.38, 0), m["gold"], seg=8)
    # upper tower with a railed balcony
    gcyl(2.3, 8.6, (0, 19.6, 0), m["wall"], verts=28, r2=2.0)
    corbels(2.3, 20.0, 16, m["stone_dark"], size=(0.35, 0.4, 0.3))
    gcyl(2.3, 0.4, (0, 20.4, 0), m["stone"], verts=32, r2=3.0)
    for k in range(24):
        a = k / 24 * math.tau
        gcyl(0.06, 0.7, (math.cos(a) * 2.85, 20.95, math.sin(a) * 2.85), m["stone"], verts=6, r2=0.08)
    gring(2.85, 0.07, (0, 21.33, 0), m["gold"], seg=48)
    # crown: flared gold ring and a tall tiled spire with gold bands, orb and finial
    gcyl(2.2, 0.35, (0, 24.05, 0), m["gold"], verts=28, r2=2.6)
    tiled_cone(2.5, 8.0, G(0, 24.2, 0), m["roof_teal"], rows=10, verts=28)
    for y in (26, 29):
        gring(2.5 * (1 - (y - 24.2) / 8) + 0.06, 0.06, (0, y, 0), m["gold"], seg=28)
    sphere(0.3, G(0, 32.5, 0), m["gold"])
    gcyl(0.12, 1.6, (0, 33.5, 0), m["gold"], verts=8, r2=0.0)
    # great hall behind the keep, with a tiled roof (ridge front to back)
    hz = -K - 3
    gbox((6, 6.4, 6), (0, 3.2, hz), m["wall"], bevel=0.05)
    for side in (-1, 1):
        tiled_slope(m["roof_red"], 6.8, 3.0, 3.8, side, 0, 6.4, overhang=0.4, rows=6, x0=G(0, 0, hz)[1], ridge_along_y=True)
    for zf in (hz + 3, hz - 3):
        pediment(-zf, 3.0, 6.4, 3.8, 0.3, m["wall"])
    gbox((0.4, 0.3, 6.9), (0, 10.25, hz), m["roof_red"], bevel=0.06)
    save("laketown-citadel", (-22, 18, 26), (0, 12, -2))


tower()
gatetower()
citadel()
