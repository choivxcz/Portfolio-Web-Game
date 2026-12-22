"""
Builds the architecture of the five landmarks in Blender and exports one .glb each.

Run (from the repo root):
  blender -b --factory-startup --python tools/blender/landmarks.py -- public/models/blender [--preview]

Writes landmark-about.glb, -skills.glb, -achievements.glb, -contact.glb and -projects.glb.
Each model sits in its landmark's local frame (origin = landmark centre at ground level,
front toward the arrival point), so the game places it with the landmark's own position
and rotation. Everything that moves, glows through glass or shows portfolio content
(crystals, medal, stained glass, clock, notes, stars, banners, lamp posts, the beacon's
glass room) stays in the game's code (src/world/scene/structures/Landmarks.tsx).

Coordinates are written in the GAME's frame (x right, y up, z toward the front) through
the g* helpers, which convert to Blender's (x, -z, y).
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import (  # noqa: E402
    tint_all,
    arch_cutter,
    box,
    column,
    cut,
    cyl,
    dome,
    export,
    finish,
    lathe,
    palette,
    pediment,
    preview,
    reset,
    ribs,
    sphere,
    tiled_cone,
    tiled_slope,
    torus,
)

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
rng = random.Random(3)
PREVIEW = "--preview" in sys.argv


def G(x, y, z):
    """Game (x, y up, z front) → Blender (x, y back, z up)."""
    return (x, -z, y)


def gbox(size, pos, mat, bevel=0.04, ry=0.0):
    """Box with game-frame size (x, y, z) at a game position, turned ry about the vertical."""
    sx, sy, sz = size
    return box((sx, sz, sy), G(*pos), mat, bevel=bevel, rot=(0, 0, ry))


def gcyl(r, h, pos, mat, verts=24, r2=None, bevel=0.0):
    """Vertical cylinder (or cone with r2 at the top) centred on a game position."""
    return cyl(r, h, G(*pos), mat, verts=verts, r2=r2, bevel=bevel)


def gring(R, r, pos, mat, seg=48):
    """Horizontal ring at a game position."""
    return torus(R, r, G(*pos), mat, seg=seg)


def front_arch(w, h, depth, pos, mat):
    """Round-topped slab facing the front, bottom centre at a game position."""
    return finish(arch_cutter(w, h, depth, G(*pos)), mat)


def front_arch_ring(w, h, depth, pos, mat, border=0.25):
    """A carved arch surround (outline only) facing the front."""
    ring = front_arch(w + border * 2, h + border, depth, (pos[0], pos[1] - 0.001, pos[2]), mat)
    cut(ring, arch_cutter(w, h, depth * 4, G(*pos)))
    return ring


def lantern(pos, mats, drop=0.5):
    """A small lantern hanging below a game position."""
    x, y, z = pos
    gcyl(0.025, drop, (x, y - drop / 2, z), mats["wood"], verts=6)
    gcyl(0.24, 0.18, (x, y - drop - 0.05, z), mats["gold"], verts=6, r2=0.02)
    gcyl(0.17, 0.36, (x, y - drop - 0.3, z), mats["glow"], verts=6, r2=0.15)
    gcyl(0.2, 0.06, (x, y - drop - 0.5, z), mats["gold"], verts=6, r2=0.12)


def cupola(r, pos, mats, roof="roof_teal"):
    """Open lantern atop a dome: slim posts round a glowing core, a small dome and a spire."""
    x, y, z = pos
    h = r * 1.4
    gcyl(r * 1.2, 0.2, (x, y + 0.1, z), mats["stone"], verts=16)
    for i in range(8):
        a = i / 8 * math.tau
        gcyl(r * 0.09, h, (x + math.cos(a) * r, y + 0.2 + h / 2, z + math.sin(a) * r), mats["stone"], verts=8)
    gcyl(r * 0.55, h * 0.7, (x, y + 0.2 + h / 2, z), mats["glow"], verts=12)
    gcyl(r * 1.25, 0.16, (x, y + h + 0.25, z), mats["gold"], verts=16)
    dome(r * 1.1, r * 0.9, G(x, y + h + 0.32, z), mats[roof], segments=24, rings=6)
    sphere(r * 0.2, G(x, y + h + r * 0.9 + 0.4, z), mats["gold"])
    gcyl(r * 0.12, 1.3, (x, y + h + r * 0.9 + 1.1, z), mats["gold"], verts=8, r2=0.0)


def ribbed_dome(r, rise, pos, mats, ribs_n, roof, sides=32):
    """Dome with gold ribs, a gilded rim and a cupola."""
    dome(r, rise, G(*pos), mats[roof], segments=sides)
    ribs(r, rise, G(*pos), mats["gold"], ribs_n, thick=max(0.06, r * 0.012))
    gring(r * 1.01, max(0.08, r * 0.018), pos, mats["gold"], seg=sides)
    cupola(max(0.6, r * 0.2), (pos[0], pos[1] + rise - 0.05, pos[2]), mats, roof)


def finish_asset(name, cam, target):
    tint_all({}, rng, default=(0.06, 0.08))  # soft-lit in the game, like the houses
    export(os.path.join(OUT, f"landmark-{name}.glb"), ao=0.45, export_vertex_color="ACTIVE", export_texcoords=False)
    if PREVIEW:
        preview(os.path.join(OUT, f"landmark-{name}-preview.png"), G(*cam), G(*target))


# ─────────────────────────── Adventurer's Journal: a domed rotunda
def about():
    reset()
    m = palette()
    gcyl(7.45, 5.2, (0, -2.6, 0), m["stone_dark"], verts=48, r2=7.3)
    for r, y0, y1 in ((7.2, 0, 0.45), (5.9, 0.45, 0.9), (4.6, 0.9, 1.3)):
        gcyl(r, y1 - y0, (0, (y0 + y1) / 2, 0), m["stone"], verts=48, bevel=0.03)
    gring(4.62, 0.04, (0, 1.3, 0), m["gold"], seg=48)
    for i in range(6):
        a = i / 6 * math.tau + math.pi / 6
        column(0.42, 5.0, G(math.cos(a) * 5.4, 0.9, math.sin(a) * 5.4), m)
    # carved entablature ring: architrave, a row of dentils, cornice
    lathe([(5.0, 5.9), (6.0, 5.9), (6.0, 6.25), (6.15, 6.3), (6.15, 6.55), (6.35, 6.62), (5.0, 6.62), (5.0, 5.9)], G(0, 0, 0), m["stone"], 64)
    for i in range(48):
        a = i / 48 * math.tau
        gbox((0.14, 0.14, 0.14), (math.cos(a) * 6.12, 6.38, math.sin(a) * 6.12), m["stone_warm"], bevel=0.01, ry=-a)
    gring(6.02, 0.06, (0, 5.95, 0), m["gold"], seg=64)
    ribbed_dome(5.9, 4.1, (0, 6.62, 0), m, 12, "roof_teal")
    for i in range(6):
        a = i / 6 * math.tau
        lantern((math.cos(a) * 5.4, 5.88, math.sin(a) * 5.4), m)
    # stele at the back in a carved border, its gold star stays in the game's code
    front_arch(3.0, 4.5, 0.45, (0, 1.25, -2.98), m["stone_dark"])
    front_arch(2.6, 4.2, 0.55, (0, 1.3, -2.9), m["stone_warm"])
    # lectern with an open journal
    lathe([(0.6, 0), (0.55, 0.15), (0.35, 0.3), (0.3, 1.0), (0.45, 1.25), (0.5, 1.32), (0.001, 1.32)], G(0, 1.3, 0), m["stone_dark"], 16)
    slab = gbox((1.5, 0.12, 1.0), (0, 2.68, 0), m["stone_warm"], bevel=0.02)
    slab.rotation_euler[0] = 0.35
    for s in (-1, 1):
        page = gbox((0.66, 0.05, 0.86), (s * 0.34, 2.8, 0.02), m["rail"], bevel=0.01)
        page.rotation_euler = (0.35, s * 0.12, 0)
    finish_asset("about", (-13, 9, 17), (0, 5, 0))


# ─────────────────────────── The Academy
def skills():
    reset()
    m = palette()
    gbox((17.4, 6.4, 17), (0, -2.6, 1), m["stone_dark"], bevel=0.05)
    gbox((17, 1.2, 15), (0, 0.6, 0.5), m["stone"], bevel=0.05)
    for i in range(3):
        gbox((16, 0.4, 1.6 + i * 0.1), (0, 0.2 + i * 0.4, 8.6 - i * 0.7), m["stone_warm"], bevel=0.04)
    # the hall, with pilasters, a moulded base and a gilded cornice
    gbox((16, 8, 12), (0, 5.2, -1), m["plaster"], bevel=0.05)
    gbox((16.3, 0.5, 12.3), (0, 1.45, -1), m["stone_warm"], bevel=0.04)
    for x in (-7.75, -3.35, 3.35, 7.75):
        gbox((0.6, 7.4, 0.25), (x, 5.2, 5.08), m["stone"], bevel=0.03)
    for z in (-6.0, -1.0, 3.8):
        for sx in (-1, 1):
            gbox((0.25, 7.4, 0.6), (sx * 8.08, 5.2, z), m["stone"], bevel=0.03)
    gbox((16.5, 0.5, 12.5), (0, 9.0, -1), m["stone"], bevel=0.05)
    for s in (-1, 1):
        gbox((16.2, 0.16, 0.12), (0, 9.15, -1 + s * 6.3), m["gold"], bevel=0)
    # carved window surrounds; the stained glass is drawn by the game inside them
    for x in (-5, -1.7, 1.7, 5):
        front_arch_ring(1.2, 3.45, 0.18, (x, 3.2, 5.09), m["stone"])
        gbox((1.9, 0.18, 0.4), (x, 3.08, 5.2), m["stone_warm"], bevel=0.03)
    # grand doorway
    front_arch_ring(2.2, 3.8, 0.4, (0, 1.2, 5.15), m["stone"], border=0.4)
    front_arch(2.2, 3.8, 0.1, (0, 1.2, 5.02), m["door"])
    # portico: six fluted columns, an entablature and a pediment
    for x in (-6, -3.6, -1.2, 1.2, 3.6, 6):
        column(0.42, 7.2, G(x, 1.2, 6.6), m)
    gbox((15.4, 0.9, 1.6), (0, 8.85, 6.4), m["stone"], bevel=0.05)
    gbox((15.8, 0.22, 1.8), (0, 9.36, 6.4), m["stone_warm"], bevel=0.03)
    pediment(-6.4, 7.6, 9.45, 2.6, 0.8, m["stone"])
    # the hall's tiled roof, ridge running front to back, with gable ends
    for side in (-1, 1):
        tiled_slope(m["roof_teal"], 13.0, 8.0, 4.2, side, 0, 9.25, overhang=0.7, rows=10, x0=G(0, 0, -1)[1], ridge_along_y=True)
    for zf in (5.0, -7.0):
        pediment(-zf, 8.0, 9.25, 4.2, 0.3, m["plaster"])
    gbox((0.5, 0.35, 13.6), (0, 13.6, -1), m["roof_teal"], bevel=0.08)
    # central tower: drum with arched openings (glass and clock are the game's), ribbed dome
    gcyl(3.3, 10, (0, 10, -3), m["plaster"], verts=32, r2=3.0)
    for y in (11.4, 13.6):
        gring(3.12 if y > 12 else 3.2, 0.12, (0, y, -3), m["stone"], seg=40)
    gcyl(3.55, 0.5, (0, 15.2, -3), m["stone"], verts=32)
    gring(3.5, 0.08, (0, 15.45, -3), m["gold"], seg=40)
    ribbed_dome(3.2, 3.3, (0, 15.45, -3), m, 10, "roof_teal")
    # corner turrets with balconies and tiled cone roofs
    for x in (-8.4, 8.4):
        gcyl(1.7, 12, (x, 6, -6.6), m["stone"], verts=20, r2=1.5)
        for y in (3.0, 6.0, 9.0):
            gring(1.62 - (y - 3) * 0.015, 0.07, (x, y, -6.6), m["stone_warm"], seg=24)
        gcyl(2.2, 0.3, (x, 10.2, -6.6), m["stone"], verts=20, r2=2.0)
        for k in range(16):
            a = k / 16 * math.tau
            gcyl(0.06, 0.6, (x + math.cos(a) * 2.05, 10.65, -6.6 + math.sin(a) * 2.05), m["stone"], verts=6, r2=0.08)
        gring(2.05, 0.06, (x, 10.98, -6.6), m["gold"], seg=32)
        gcyl(1.65, 1.0, (x, 11.5, -6.6), m["plaster"], verts=20)
        gring(2.08, 0.07, (x, 12.02, -6.6), m["gold"], seg=32)
        tiled_cone(2.15, 4.4, G(x, 12.0, -6.6), m["roof_teal"], rows=7, verts=20)
        gcyl(0.14, 0.9, (x, 16.8, -6.6), m["gold"], verts=8, r2=0.0)
    finish_asset("skills", (-20, 13, 27), (0, 7, 0))


# ─────────────────────────── Hall of Achievements: octagonal domed hall
def achievements():
    reset()
    m = palette()
    gbox((17.4, 5.4, 17.4), (0, -2.4, 0), m["stone_dark"], bevel=0.05)
    gbox((17, 0.6, 17), (0, 0.3, 0), m["stone_warm"], bevel=0.05)
    gbox((15, 1.0, 15), (0, 0.8, 0), m["stone_warm"], bevel=0.05)
    for i in range(8):
        a = i / 8 * math.tau
        column(0.5, 6.2, G(math.cos(a) * 6.8, 1.3, math.sin(a) * 6.8), m)
    # octagonal entablature and a ribbed octagonal dome (corners over the columns)
    lathe([(6.3, 7.5), (7.6, 7.5), (7.6, 8.2), (7.8, 8.25), (7.8, 8.4), (6.3, 8.4), (6.3, 7.5)], G(0, 0, 0), m["stone"], 8, smooth=False)
    gring(7.6, 0.08, (0, 7.52, 0), m["gold"], seg=8)
    ribbed_dome(7.5, 5.2, (0, 8.4, 0), m, 8, "roof_red", sides=8)
    # the entrance arch at the front
    gate = gbox((5.6, 6.4, 1.1), (0, 4.5, 8), m["stone"], bevel=0.06)
    cut(gate, arch_cutter(3.2, 5.5, 2.0, G(0, 1.3, 8)))
    front_arch_ring(3.2, 5.5, 1.2, (0, 1.3, 8.05), m["stone_warm"], border=0.22)
    gbox((0.6, 0.6, 0.2), (0, 7.4, 8.6), m["gold"], bevel=0.02, ry=0)
    # back wall with a carved ring for the rose window (its glass is the game's)
    gbox((11.9, 6.2, 0.9), (0, 4.4, -7.4), m["stone_dark"], bevel=0.05)
    gring(1.62, 0.2, (0, 5.1, -6.9), m["stone"], seg=40)
    for x in (-3.0, 3.0):
        gbox((0.4, 6.2, 0.3), (x, 4.4, -6.85), m["stone"], bevel=0.03)
    # pedestal for the floating medal
    lathe([(1.9, 0), (1.85, 0.2), (1.5, 0.35), (1.4, 1.45), (1.7, 1.6), (0.001, 1.6)], G(0, 1.3, 0), m["stone"], 8, smooth=False)
    gring(1.45, 0.05, (0, 2.75, 0), m["gold"], seg=8)
    finish_asset("achievements", (-15, 10, 21), (0, 6, 0))


# ─────────────────────────── Communication Beacon: the signal tower
def contact():
    reset()
    m = palette()
    gcyl(5.4, 5, (0, -2.4, 0), m["stone_dark"], verts=8, r2=4.9)
    gcyl(5.0, 1.2, (0, 0.6, 0), m["stone_warm"], verts=8, r2=4.6, bevel=0.04)
    tower = gcyl(3.2, 18, (0, 10.2, 0), m["stone"], verts=8, r2=2.5, bevel=0.04)
    for y in (4.5, 9, 13.5, 18):
        r = 3.25 - y * 0.035
        gcyl(r + 0.08, 0.35, (0, y, 0), m["stone_dark"], verts=8, r2=r + 0.05, bevel=0.03)
    # buttresses round the base, leaving the door side (front) open
    for i in range(8):
        a = i / 8 * math.tau + math.pi / 8
        if i in (0, 7):
            continue
        b = gbox((0.7, 4.2, 1.1), (math.sin(a) * 3.35, 2.6, math.cos(a) * 3.35), m["stone_warm"], bevel=0.05, ry=a)
        gbox((0.75, 0.3, 1.2), (math.sin(a) * 3.35, 4.75, math.cos(a) * 3.35), m["stone"], bevel=0.04, ry=a)
    # arched door facing the arrival point
    front_arch_ring(1.4, 2.6, 0.5, (0, 1.2, 3.1), m["stone_warm"], border=0.35)
    front_arch(1.4, 2.6, 0.1, (0, 1.2, 2.95), m["door"])
    # glowing windows in carved frames up the tower
    for y in (6, 12):
        r = 3.1 - y * 0.035
        for k in (0, 2, 4, 6):
            a = k / 8 * math.tau + math.pi / 8
            x, z = math.sin(a) * r, math.cos(a) * r
            gbox((0.62, 1.3, 0.1), (x, y, z), m["glow"], bevel=0, ry=a)
            gbox((0.85, 0.16, 0.2), (x * 1.02, y - 0.72, z * 1.02), m["stone_warm"], bevel=0.02, ry=a)
            gbox((0.85, 0.16, 0.2), (x * 1.02, y + 0.72, z * 1.02), m["stone_warm"], bevel=0.02, ry=a)
    # gallery: a wide balcony with a railing, round the lantern room
    gcyl(3.6, 0.7, (0, 19.4, 0), m["stone"], verts=24, r2=4.3, bevel=0.03)
    for k in range(24):
        a = k / 24 * math.tau
        gcyl(0.07, 0.8, (math.cos(a) * 4.1, 20.15, math.sin(a) * 4.1), m["stone"], verts=6, r2=0.09)
    gring(4.1, 0.08, (0, 20.58, 0), m["gold"], seg=48)
    for i in range(4):
        a = i / 4 * math.tau + math.pi / 4
        gbox((0.45, 3.6, 0.45), (math.sin(a) * 2.3, 21.4, math.cos(a) * 2.3), m["stone"], bevel=0.04, ry=a)
    gcyl(3.55, 0.2, (0, 23.35, 0), m["gold"], verts=8)
    tiled_cone(3.4, 3.8, G(0, 23.4, 0), m["roof_teal"], rows=7, verts=8)
    gcyl(0.3, 1.4, (0, 27.7, 0), m["gold"], verts=8, r2=0.0)
    gcyl(0.05, 2.2, (0, 29.3, 0), m["wood"], verts=6)
    finish_asset("contact", (-14, 16, 24), (0, 12, 0))


# ─────────────────────────── Expedition Board: the notice board's frame
def projects():
    reset()
    m = palette()
    gbox((5.9, 0.4, 0.9), (0, 0.2, 0), m["stone_warm"], bevel=0.04)
    for x in (-2.5, 2.5):
        gbox((0.6, 0.5, 0.6), (x, 0.65, 0), m["stone_dark"], bevel=0.05)
        gbox((0.38, 4.0, 0.38), (x, 2.4, 0), m["wood"], bevel=0.04)
        gbox((0.46, 0.12, 0.46), (x, 4.4, 0), m["gold"], bevel=0.02)
        brace = gbox((0.16, 0.9, 0.16), (x, 3.95, 0.35), m["wood"], bevel=0.02)
        brace.rotation_euler[0] = -0.75
        lantern((x + (0.45 if x > 0 else -0.45), 4.25, 0.6), m, drop=0.35)
    gbox((5, 2.9, 0.22), (0, 2.2, 0), m["door"], bevel=0.03)
    for y in (3.72, 0.68):
        gbox((5.3, 0.16, 0.32), (0, y, 0.05), m["wood"], bevel=0.03)
    gbox((2.4, 0.5, 0.1), (0, 4.05, 0.14), m["door"], bevel=0.02)
    # tiled gable roof over the board, with gilded finials
    for side in (-1, 1):
        tiled_slope(m["roof_red"], 6.6, 1.0, 1.05, side, 0, 4.5, overhang=0.3, rows=5)
    gbox((6.7, 0.22, 0.3), (0, 5.6, 0), m["roof_red"], bevel=0.06)
    for x in (-3.3, 3.3):
        gcyl(0.09, 0.45, (x, 5.65, 0), m["gold"], verts=8, r2=0.0)
    # crates and a barrel
    gbox((0.9, 0.9, 0.9), (-3.6, 0.45, 1.2), m["wood"], bevel=0.05, ry=0.4)
    gbox((0.6, 0.6, 0.6), (-3.3, 1.2, 1.1), m["door"], bevel=0.04, ry=0.9)
    lathe([(0.4, 0), (0.46, 0.3), (0.48, 0.55), (0.46, 0.8), (0.4, 1.1), (0.001, 1.1)], G(-4.6, 0, 0.2), m["wood"], 16)
    for y in (0.25, 0.85):
        gring(0.465, 0.03, (-4.6, y, 0.2), m["gold"], seg=16)
    finish_asset("projects", (-6, 4, 9), (0, 2.5, 0))


about()
skills()
achievements()
contact()
projects()
