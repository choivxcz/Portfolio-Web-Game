"""
Builds the storybook townhouse in Blender and exports it as a .glb for the 3D world.

Run (from the repo root):
  blender -b --factory-startup --python tools/blender/townhouse.py -- public/models/blender

Writes townhouse-red.glb and townhouse-blue.glb (two roof/plaster colour schemes).
Reference size: 6 m wide, 5 m deep footprint; the front faces -Y in Blender, which the
glTF exporter turns into +Z, the front the game expects. Objects are joined per material
so each house loads as a handful of meshes. Material names must not contain
"leaf", "flower" or "pine" (the game would treat them as foliage) or "rock".
"""
import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import arch_cutter, box, cut, cyl, export, finish, gable_end, material, preview, sphere, tiled_slope  # noqa: E402

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
PREVIEW = "--preview" in sys.argv

W, D = 6.0, 5.0  # stone ground-floor footprint
PLINTH = 0.5
G0, GH = PLINTH, 2.7  # ground floor
JET = 0.32  # how far the upper storey overhangs
U0, UH = G0 + GH, 2.5  # upper storey
UW, UD = W + JET * 2, D + JET * 2
TOP = U0 + UH
RISE = UD * 0.62


def arch_window(mats, w, h, wall_y, x, z, facing=-1, recess=0.18, shutters=True, flowers=True):
    """Arched window set into a wall facing ±Y: a stone frame, recessed glass, shutters, a flower box."""
    y_out = wall_y + facing * 0.06
    # frame: an arched ring standing proud of the wall
    frame = arch_cutter(w + 0.3, h + 0.15, 0.1, (x, y_out, z - 0.08))
    finish(frame, mats["stone"])
    hole = arch_cutter(w, h, 0.4, (x, y_out, z))
    cut(frame, hole)
    # glass set back into the wall
    pane = arch_cutter(w, h, 0.03, (x, wall_y - facing * recess, z))
    finish(pane, mats["glass"], smooth=False)
    box((0.05, 0.04, h * 0.9), (x, wall_y - facing * (recess - 0.03), z + h * 0.45), mats["wood"], bevel=0)
    if shutters:
        for s in (-1, 1):
            box((w * 0.55, 0.06, h * 0.78), (x + s * (w * 0.5 + w * 0.3), y_out + facing * 0.02, z + h * 0.42), mats["shutter"], bevel=0.02)
    if flowers:
        box((w + 0.25, 0.32, 0.22), (x, y_out + facing * 0.16, z - 0.18), mats["wood"], bevel=0.02)
        for k, fx in enumerate((-0.32, 0, 0.32)):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.16, location=(x + fx * w, y_out + facing * 0.18, z - 0.02))
            finish(bpy.context.active_object, mats["bloom_a" if k != 1 else "bloom_b"], smooth=False)


def build(roof_hex, plaster_hex, turret_hex, name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = {
        "stone": material("stone", "#d9cfbd"),
        "stone_dark": material("stone_dark", "#a79c8c"),
        "plaster": material("plaster", plaster_hex),
        "wood": material("timber", "#5d4130"),
        "door": material("door", "#7a4b2c"),
        "roof": material("roof", roof_hex),
        "turret_roof": material("turret_roof", turret_hex),
        "glass": material("glass", "#3b4a63"),
        "shutter": material("shutter", "#4d7d8c"),
        "gold": material("gold", "#efc463"),
        "bloom_a": material("bloom_a", "#e0574a"),
        "bloom_b": material("bloom_b", "#f2c84b"),
        "rail": material("rail", "#f2e8d2"),
    }

    # ── plinth and stone ground floor, with corner quoins
    box((W + 0.4, D + 0.4, PLINTH), (0, 0, PLINTH / 2), mats["stone_dark"], bevel=0.06)
    ground = box((W, D, GH), (0, 0, G0 + GH / 2), mats["stone"], bevel=0.04)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for k in range(4):
                big = k % 2 == 0
                box(
                    (0.62 if big else 0.5, 0.5 if big else 0.62, 0.5),
                    (sx * W / 2, sy * D / 2, G0 + 0.32 + k * 0.62),
                    mats["stone_dark"] if big else mats["stone"],
                    bevel=0.05,
                )
    # arched doorway cut into the stone, a wooden door set back inside
    door_x = -W * 0.18
    cut(ground, arch_cutter(1.15, 2.35, 0.8, (door_x, -D / 2, G0)))
    door = arch_cutter(1.15, 2.35, 0.08, (door_x, -D / 2 + 0.2, G0))
    finish(door, mats["door"])
    surround = arch_cutter(1.6, 2.65, 0.14, (door_x, -D / 2 - 0.05, G0 - 0.02))
    finish(surround, mats["stone"])
    cut(surround, arch_cutter(1.15, 2.35, 0.6, (door_x, -D / 2 - 0.05, G0)))
    box((1.9, 0.9, 0.24), (door_x, -D / 2 - 0.55, PLINTH - 0.1), mats["stone"], bevel=0.04)
    # ground-floor window with its opening cut into the wall
    cut(ground, arch_cutter(0.95, 1.4, 0.5, (W * 0.24, -D / 2, G0 + 0.85)))
    arch_window(mats, 0.95, 1.4, -D / 2, W * 0.24, G0 + 0.85)
    # ── jettied upper storey: plaster with a timber frame
    box((UW + 0.06, UD + 0.06, 0.22), (0, 0, U0 - 0.06), mats["wood"], bevel=0.03)
    upper = box((UW, UD, UH), (0, 0, U0 + UH / 2), mats["plaster"], bevel=0.03)
    for face_y, span in ((-UD / 2 - 0.03, UW), (UD / 2 + 0.03, UW)):
        posts = max(3, round(span / 1.5))
        for i in range(posts + 1):
            box((0.16, 0.08, UH), (-span / 2 + i * span / posts, face_y, U0 + UH / 2), mats["wood"], bevel=0.02)
        for z in (U0 + 0.08, U0 + UH - 0.08):
            box((span + 0.1, 0.09, 0.18), (0, face_y, z), mats["wood"], bevel=0.02)
        for s in (-1, 1):
            reach = 0.8
            ang = math.atan2(UH * 0.55, reach)
            box((0.13, 0.07, math.hypot(reach, UH * 0.55)), (s * (span / 2 - reach / 2), face_y, U0 + UH * 0.3), mats["wood"], bevel=0.01, rot=(0, s * (math.pi / 2 - ang), 0))
    for face_x in (-UW / 2 - 0.03, UW / 2 + 0.03):
        for i in range(4):
            box((0.08, 0.16, UH), (face_x, -UD / 2 + i * UD / 3, U0 + UH / 2), mats["wood"], bevel=0.02)
        for z in (U0 + 0.08, U0 + UH - 0.08):
            box((0.09, UD + 0.1, 0.18), (face_x, 0, z), mats["wood"], bevel=0.02)
    # upper windows cut through the plaster, front and back
    cut(upper, arch_cutter(0.95, 1.4, 0.6, (-UW * 0.3, -UD / 2, U0 + 0.7)))
    arch_window(mats, 0.95, 1.4, -UD / 2, -UW * 0.3, U0 + 0.7)
    cut(upper, arch_cutter(0.95, 1.4, 0.6, (0, UD / 2, U0 + 0.7)))
    arch_window(mats, 0.95, 1.4, UD / 2, 0, U0 + 0.7, facing=1)

    # ── front balcony with a cream balustrade and a glazed door
    bx = 0.3
    box((2.2, 0.8, 0.12), (bx, -UD / 2 - 0.4, U0 + 0.02), mats["wood"], bevel=0.02)
    for s in (-0.95, 0.95):
        box((0.1, 0.1, 0.7), (bx + s, -UD / 2 - 0.55, U0 - 0.3), mats["wood"], bevel=0.01, rot=(-0.6, 0, 0))
    box((2.25, 0.08, 0.08), (bx, -UD / 2 - 0.76, U0 + 0.84), mats["rail"], bevel=0.02)
    for i in range(9):
        cyl(0.035, 0.74, (bx - 1.05 + i * 0.2625, -UD / 2 - 0.76, U0 + 0.45), mats["rail"], verts=8, r2=0.045)
    for px, mk in ((-0.75, "bloom_b"), (0.75, "bloom_a")):
        cyl(0.13, 0.22, (bx + px, -UD / 2 - 0.62, U0 + 0.2), mats["roof"], verts=10, r2=0.1)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.18, location=(bx + px, -UD / 2 - 0.62, U0 + 0.42))
        finish(bpy.context.active_object, mats[mk], smooth=False)
    cut(upper, arch_cutter(0.9, 1.9, 0.6, (bx, -UD / 2, U0 + 0.15)))
    finish(arch_cutter(0.9, 1.9, 0.06, (bx, -UD / 2 + 0.12, U0 + 0.15)), mats["door"])
    finish(arch_cutter(0.55, 0.95, 0.03, (bx, -UD / 2 + 0.08, U0 + 0.8)), mats["glass"], smooth=False)

    # ── steep side-gabled roof of overlapping tile rows, ridge running along X
    gable = UD / 2 + 0.5
    for side in (-1, 1):
        tiled_slope(mats["roof"], UW + 1.0, UD / 2, RISE, side, 0, TOP)
    box((UW + 1.06, 0.5, 0.36), (0, 0, TOP + RISE + 0.18), mats["roof"], bevel=0.08)
    # plaster gable ends with a timber trim
    for sx in (-1, 1):
        gable_end(sx * UW / 2, UD / 2, TOP, RISE, 0.2, mats["plaster"])
        box((0.12, 0.12, RISE + 0.2), (sx * (UW / 2 + 0.05), 0, TOP + RISE / 2), mats["wood"], bevel=0.02)
    for sx in (-1, 1):
        cyl(0.09, 0.5, (sx * (UW / 2 + 0.5), 0, TOP + RISE + 0.6), mats["gold"], verts=10, r2=0.0)
        sphere(0.12, (sx * (UW / 2 + 0.5), 0, TOP + RISE + 0.35), mats["gold"])
    # twin dormers on the front slope
    for fx in (-0.22, 0.22):
        x = fx * UW
        y = -UD * 0.22
        z = TOP + RISE * 0.42
        dorm = box((1.3, 1.6, 1.2), (x, y + 0.2, z + 0.5), mats["plaster"], bevel=0.03)
        cut(dorm, arch_cutter(0.5, 0.75, 0.6, (x, y - 0.6, z + 0.25)))
        finish(arch_cutter(0.5, 0.75, 0.03, (x, y - 0.45, z + 0.25)), mats["glass"], smooth=False)
        for s in (-1, 1):
            box((0.95, 1.85, 0.12), (x + s * 0.36, y + 0.15, z + 1.36), mats["roof"], bevel=0.04, rot=(0, s * 0.78, 0))

    # ── round corner turret with a conical roof and a gold finial (front right)
    tx, ty = UW / 2 - 0.2, -UD / 2 + 0.2
    th = UH + RISE * 0.55
    turret = cyl(0.85, th, (tx, ty, U0 + th / 2), mats["plaster"], verts=28, bevel=0.0)
    cyl(0.95, 0.3, (tx, ty, U0 + 0.05), mats["wood"], verts=28, r2=0.75)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.9, minor_radius=0.06, major_segments=32, minor_segments=8, location=(tx, ty, TOP + RISE * 0.55 - 0.08))
    finish(bpy.context.active_object, mats["gold"])
    cyl(1.12, 2.5, (tx, ty, TOP + RISE * 0.55 + 1.2), mats["turret_roof"], verts=28, r2=0.02)
    cyl(0.07, 0.6, (tx, ty, TOP + RISE * 0.55 + 2.7), mats["gold"], verts=8, r2=0.0)
    sphere(0.1, (tx, ty, TOP + RISE * 0.55 + 2.45), mats["gold"])
    cut(turret, arch_cutter(0.45, 0.8, 0.6, (tx, ty - 0.85, U0 + UH * 0.45)))
    finish(arch_cutter(0.45, 0.8, 0.03, (tx, ty - 0.72, U0 + UH * 0.45)), mats["glass"], smooth=False)

    # ── chimney at the back
    cx = -UW * 0.3
    box((0.7, 0.7, RISE * 1.2 + 1), (cx, UD * 0.15, TOP + RISE * 0.55), mats["stone_dark"], bevel=0.04)
    box((0.92, 0.92, 0.18), (cx, UD * 0.15, TOP + RISE * 1.15 + 0.55), mats["stone"], bevel=0.04)

    # ── lantern beside the door
    lx = door_x - 1.15
    box((0.06, 0.34, 0.06), (lx, -D / 2 - 0.16, G0 + 2.2), mats["wood"], bevel=0)
    box((0.2, 0.2, 0.28), (lx, -D / 2 - 0.3, G0 + 2.0), mats["gold"], bevel=0.02)
    cyl(0.18, 0.16, (lx, -D / 2 - 0.3, G0 + 2.22), mats["turret_roof"], verts=4, r2=0.0)

    export(os.path.join(OUT, f"{name}.glb"))
    if PREVIEW:
        preview(os.path.join(OUT, f"{name}-preview.png"), (-11, -13, 9), (0, 0, 4.5))



build("#d0663f", "#f3ecdf", "#4a8c84", "townhouse-red")
build("#4a8c84", "#f6dcc6", "#d0663f", "townhouse-blue")
