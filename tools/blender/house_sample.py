"""
A sample "hero" house at a much higher level of detail, plus an anime-style render of it
for review before the village is rebuilt this way.

Run (from the repo root):
  blender -b --factory-startup --python tools/blender/house_sample.py -- <out_dir>

Writes house-sample.glb and house-sample-front.png / house-sample-side.png (EEVEE renders
with cel shading, ink outlines and a sky, close to how the game draws it).
Front faces -Y in Blender (+Z in the game), as in the other scripts.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import arch_cutter, box, cut, cyl, export, finish, gable_end, lin, material, sphere, torus  # noqa: E402

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
rng = random.Random(7)

W, D = 6.4, 5.2  # ground floor footprint
G0, GH = 0.45, 2.9  # stone ground floor
JET = 0.4
U0, UH = G0 + GH, 2.6  # plaster upper floor
UW, UD = W + JET * 2, D + JET * 2
TOP = U0 + UH
RISE = 3.9
EAVE = 0.75


def mesh_object(name, bm, mat, smooth=True, bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return finish(o, mat, bevel=bevel, smooth=smooth)


def add_box(bm, center, size, rot=Matrix.Identity(4)):
    m = Matrix.Translation(center) @ rot @ Matrix.Diagonal((*size, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


# ───────────────────────── stonework: coursed blocks of varied size, slightly proud
def hole_half_width(op, z):
    """Half-width of an arched opening (cx, half_w, z0, spring, r) at height z, 0 outside it."""
    _, hw, z0, spring, r = op
    if z < z0:
        return 0.0
    if z <= spring:
        return hw
    return math.sqrt(max(0.0, r * r - (z - spring) ** 2))


def stone_walls(mat, openings):
    """Coursed stones on all four walls, split around the front wall's arched openings."""
    bm = bmesh.new()
    course_h = 0.42
    courses = int(GH / course_h) + 1
    sides = [((-W / 2, -D / 2), (W / 2, -D / 2), (0, -1)), ((W / 2, -D / 2), (W / 2, D / 2), (1, 0)), ((W / 2, D / 2), (-W / 2, D / 2), (0, 1)), ((-W / 2, D / 2), (-W / 2, -D / 2), (-1, 0))]
    for side_i, ((ax, ay), (bx, by), (nx, ny)) in enumerate(sides):
        length = math.hypot(bx - ax, by - ay)
        dx, dy = (bx - ax) / length, (by - ay) / length
        for c in range(courses):
            z = G0 + c * course_h + course_h / 2
            if z > G0 + GH:
                break
            t = (c % 2) * 0.35  # stagger joints course to course
            while t < length:
                w = rng.uniform(0.55, 1.0)
                w = min(w, length - t)
                if w < 0.15:
                    break
                pieces = [(t, t + w)]
                if side_i == 0:  # front wall runs along +x from x = -W/2
                    for op in openings:
                        hw = max(hole_half_width(op, z - course_h / 2), hole_half_width(op, z + course_h / 2))
                        if hw <= 0:
                            continue
                        h0, h1 = op[0] + W / 2 - hw, op[0] + W / 2 + hw
                        kept = []
                        for a, b in pieces:
                            if b <= h0 or a >= h1:
                                kept.append((a, b))
                                continue
                            if h0 - a > 0.14:
                                kept.append((a, h0))
                            if b - h1 > 0.14:
                                kept.append((h1, b))
                        pieces = kept
                for a, b in pieces:
                    mid = (a + b) / 2
                    cx, cy = ax + dx * mid + nx * 0.03, ay + dy * mid + ny * 0.03
                    depth = 0.22 + rng.uniform(-0.03, 0.05)
                    rot = Matrix.Rotation(math.atan2(dy, dx), 4, "Z") @ Matrix.Rotation(rng.uniform(-0.02, 0.02), 4, "X")
                    add_box(bm, Vector((cx, cy, z + rng.uniform(-0.02, 0.02))), (b - a - 0.06, depth, course_h - 0.06), rot)
                t += w
    return mesh_object("stones", bm, mat, smooth=False, bevel=0.045)


def arch_voussoirs(cx, y, z0, w, h, mat_stone, mat_key, depth=0.3):
    """A ring of wedge stones round an arched opening (bottom centre cx, z0, facing -Y)."""
    r = w / 2 + 0.16
    spring = z0 + h - w / 2
    n = 9
    bm = bmesh.new()
    for i in range(n):
        a0 = math.pi * i / n
        a1 = math.pi * (i + 1) / n
        ri, ro = w / 2 + 0.02, r + 0.12
        pts = []
        for a, rr in ((a0, ri), (a1, ri), (a1, ro), (a0, ro)):
            pts.append((cx + math.cos(a) * rr, spring + math.sin(a) * rr))
        verts = [bm.verts.new((x, y - depth / 2, z)) for x, z in pts] + [bm.verts.new((x, y + depth / 2, z)) for x, z in pts]
        for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
            bm.faces.new([verts[k] for k in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = mesh_object("voussoirs", bm, mat_stone, smooth=False, bevel=0.03)
    # keystone in a contrasting stone
    box((0.32, depth + 0.06, 0.42), (cx, y, spring + r - 0.02), mat_key, bevel=0.04)
    # jambs: stacked blocks down both sides
    for s in (-1, 1):
        for k in range(int((spring - z0) / 0.42) + 1):
            zz = z0 + 0.21 + k * 0.42
            if zz > spring:
                break
            box((0.3 + (k % 2) * 0.08, depth, 0.38), (cx + s * (w / 2 + 0.16), y, zz), mat_stone, bevel=0.035)
    return o


# ───────────────────────── roof: individual curved tiles, a gentle sag and thick eaves
def tile_roof(mat_tile, mat_ridge, mat_board):
    run = UD / 2 + EAVE
    ang = math.atan2(RISE, UD / 2)
    slope = run / math.cos(ang)
    length = UW + 1.1
    tile_w, tile_l = 0.34, 0.42
    rows = int(slope / (tile_l * 0.72)) + 1
    cols = int(length / tile_w) + 1
    for side in (-1, 1):
        bm = bmesh.new()
        for r in range(rows):
            s = slope - r * tile_l * 0.72  # distance up the slope from the eave, top row last
            s = max(0.0, s)
            d = slope - s
            for c in range(cols):
                x = -length / 2 + (c + 0.5 + (r % 2) * 0.5) * tile_w
                if abs(x) > length / 2 - 0.05:
                    continue
                # the ridge sags a little toward the middle, the eave lifts at its ends
                sag = 0.12 * (1 - (2 * x / length) ** 2)
                lift = 0.1 * (2 * abs(x) / length) ** 4
                along = d  # metres from the eave
                yy = side * (run - along * math.cos(ang))
                zz = TOP - EAVE * math.tan(ang) + along * math.sin(ang) - sag * (along / slope) + lift * (1 - along / slope)
                # a half-cylinder tile, laid along the slope
                m = Matrix.Translation((x, yy, zz + 0.06)) @ Matrix.Rotation(-side * ang, 4, "X") @ Matrix.Rotation(math.pi / 2, 4, "X")
                geom = bmesh.ops.create_cone(bm, cap_ends=False, segments=8, radius1=tile_w * 0.55, radius2=tile_w * 0.5, depth=tile_l, matrix=m)
                # keep only the upper half of each cone ring (a curved tile, not a pipe)
                drop = [v for v in geom["verts"] if (m.inverted() @ v.co).y < -0.01]
                for v in drop:
                    v.co = m @ Vector(((m.inverted() @ v.co).x, -0.01, (m.inverted() @ v.co).z))
        mesh_object(f"tiles{side}", bm, mat_tile, smooth=True)
        # thick eave board along the bottom edge
        ey = side * (run - 0.05)
        ez = TOP - EAVE * math.tan(ang) - 0.05
        box((length + 0.1, 0.18, 0.32), (0, ey, ez), mat_board, bevel=0.04, rot=(side * 0.2, 0, 0))
    # barge boards along both gable verges
    for sx in (-1, 1):
        for side in (-1, 1):
            ez = TOP - EAVE * math.tan(ang)
            box((0.14, slope + 0.1, 0.34), (sx * (length / 2 + 0.02), side * run / 2, (ez + TOP + RISE) / 2 + 0.14), mat_board, bevel=0.03, rot=(-side * ang, 0, 0))
    # rounded ridge cap and gilded finials
    rid = cyl(0.2, length + 0.2, (0, 0, TOP + RISE + 0.1), mat_ridge, verts=12, rot=(0, math.pi / 2, 0))
    for sx in (-1, 1):
        x = sx * (length / 2 + 0.1)
        sphere(0.16, (x, 0, TOP + RISE + 0.28), material_cache["gold"])
        cyl(0.07, 0.5, (x, 0, TOP + RISE + 0.6), material_cache["gold"], verts=8, r2=0.0)


def window(x, y, z, w, h, facing=-1, flowers=True):
    """Arched window: stone surround, recessed glass with mullions, planked shutters, flower box."""
    m = material_cache
    frame = finish(arch_cutter(w + 0.32, h + 0.18, 0.16, (x, y + facing * 0.06, z - 0.1)), m["stone_light"])
    cut(frame, arch_cutter(w, h, 0.6, (x, y + facing * 0.06, z)))
    finish(arch_cutter(w, h, 0.04, (x, y - facing * 0.14, z)), m["glass"], smooth=False)
    box((0.06, 0.05, h - 0.1), (x, y - facing * 0.1, z + (h - 0.1) / 2), m["wood_dark"], bevel=0)
    box((w, 0.05, 0.06), (x, y - facing * 0.1, z + h * 0.55), m["wood_dark"], bevel=0)
    for s in (-1, 1):
        sx = x + s * (w / 2 + 0.33)
        for k in range(3):  # three vertical planks per shutter
            box((0.19, 0.06, h * 0.86), (sx - 0.19 + k * 0.19, y + facing * 0.1, z + h * 0.43), m["shutter"], bevel=0.015)
        for zz in (z + h * 0.2, z + h * 0.66):  # cross battens
            box((0.6, 0.04, 0.07), (sx, y + facing * 0.14, zz), m["shutter_dark"], bevel=0.01)
    if flowers:
        box((w + 0.3, 0.36, 0.26), (x, y + facing * 0.24, z - 0.2), m["wood"], bevel=0.03)
        for k in range(7):
            fx = x - (w + 0.1) / 2 + k * (w + 0.1) / 6
            sphere(0.13, (fx, y + facing * 0.24, z - 0.02 + rng.uniform(0, 0.06)), m["leaf_green"], seg=8)
            sphere(0.075, (fx + 0.04, y + facing * 0.34, z + 0.08 + rng.uniform(0, 0.06)), m[rng.choice(["bloom_red", "bloom_gold", "bloom_pink"])], seg=8)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global material_cache
    material_cache = m = {
        "stone": material("stone", "#cfc3ad"),
        "stone_light": material("stone_light", "#e7dcc6"),
        "stone_dark": material("stone_dark", "#9c917f"),
        "plaster": material("plaster", "#f6ecda"),
        "wood": material("timber", "#7a5236"),
        "wood_dark": material("timber_dark", "#4e3423"),
        "door": material("door", "#8a5a34"),
        "iron": material("iron", "#3a3a44"),
        "tile": material("roof_tile", "#c8553a"),
        "ridge": material("roof_ridge", "#a84432"),
        "glass": material("glass", "#3b5470"),
        "shutter": material("shutter", "#3f8a8c"),
        "shutter_dark": material("shutter_dark", "#2f6b6d"),
        "gold": material("gold", "#efc463"),
        "glow": material("glow", "#ffe39a"),
        "leaf_green": material("leaf_bush", "#4f9a46"),
        "bloom_red": material("bloom_red", "#e0574a"),
        "bloom_gold": material("bloom_gold", "#f2c84b"),
        "bloom_pink": material("bloom_pink", "#f59ac8"),
        "awning_a": material("awning_a", "#f3ead6"),
        "awning_b": material("awning_b", "#3f8a8c"),
        "pot": material("pot", "#b9673f"),
    }

    # ── plinth, core walls (behind the stones) and the coursed stonework
    box((W + 0.5, D + 0.5, G0), (0, 0, G0 / 2), m["stone_dark"], bevel=0.06)
    core = box((W - 0.1, D - 0.1, GH), (0, 0, G0 + GH / 2), m["stone_dark"], bevel=0)
    dx = -W * 0.2
    wx = W * 0.22
    stone_walls(m["stone"], [(dx, 0.97, G0, G0 + 1.85, 0.95), (wx, 0.68, G0 + 0.72, G0 + 1.77, 0.68)])

    # ── front door: arched opening with voussoirs, planked door with iron straps, step, lantern
    cut(core, arch_cutter(1.3, 2.5, 1.2, (dx, -D / 2, G0)))
    arch_voussoirs(dx, -D / 2 - 0.05, G0, 1.3, 2.5, m["stone_light"], m["stone"])
    door = finish(arch_cutter(1.3, 2.5, 0.1, (dx, -D / 2 + 0.25, G0)), m["door"])
    for k in range(5):
        box((0.03, 0.04, 2.2), (dx - 0.52 + k * 0.26, -D / 2 + 0.19, G0 + 1.1), m["wood_dark"], bevel=0)
    for zz in (G0 + 0.5, G0 + 1.6):
        box((1.1, 0.05, 0.08), (dx, -D / 2 + 0.17, zz), m["iron"], bevel=0.01)
    sphere(0.06, (dx + 0.4, -D / 2 + 0.14, G0 + 1.1), m["iron"], seg=8)
    for k in range(2):
        box((1.9 - k * 0.3, 0.55, 0.18), (dx, -D / 2 - 0.45 - (1 - k) * 0.25, 0.09 + k * 0.18), m["stone_light"], bevel=0.04)
    # lantern on a curled bracket
    lx = dx + 1.25
    box((0.05, 0.4, 0.05), (lx, -D / 2 - 0.22, G0 + 2.35), m["iron"], bevel=0)
    torus(0.1, 0.02, (lx, -D / 2 - 0.4, G0 + 2.27), m["iron"], seg=12, rot=(math.pi / 2, 0, 0))
    cyl(0.16, 0.12, (lx, -D / 2 - 0.42, G0 + 2.12), m["iron"], verts=6, r2=0.02)
    cyl(0.12, 0.3, (lx, -D / 2 - 0.42, G0 + 1.92), m["glow"], verts=6, r2=0.1)

    # ── ground-floor window with a striped awning on brackets
    cut(core, arch_cutter(1.0, 1.5, 1.2, (wx, -D / 2, G0 + 0.85)))
    window(wx, -D / 2 - 0.05, G0 + 0.85, 1.0, 1.5)
    for k in range(6):  # stripes
        stripe = box((0.3, 0.9, 0.05), (wx - 0.75 + k * 0.3, -D / 2 - 0.55, G0 + 2.55), m["awning_a" if k % 2 == 0 else "awning_b"], bevel=0.01, rot=(0.45, 0, 0))
    for k in range(6):  # scalloped hem
        sphere(0.15, (wx - 0.75 + k * 0.3, -D / 2 - 0.95, G0 + 2.33), m["awning_a" if k % 2 == 0 else "awning_b"], seg=8, scale=(1, 0.3, 0.6))
    for s in (-1, 1):
        box((0.05, 0.8, 0.05), (wx + s * 0.85, -D / 2 - 0.45, G0 + 2.3), m["iron"], bevel=0, rot=(0.6, 0, 0))

    # ── jettied upper storey: plaster, chunky timber frame with curved-look braces
    box((UW + 0.1, UD + 0.1, 0.26), (0, 0, U0 - 0.08), m["wood_dark"], bevel=0.04)
    for k in range(12):  # joist ends under the overhang
        box((0.16, 0.22, 0.2), (-UW / 2 + 0.3 + k * (UW - 0.6) / 11, -UD / 2 + 0.05, U0 - 0.25), m["wood_dark"], bevel=0.03)
    upper = box((UW, UD, UH), (0, 0, U0 + UH / 2), m["plaster"], bevel=0.04)
    for fy in (-UD / 2 - 0.04, UD / 2 + 0.04):
        for k in range(6):
            x = -UW / 2 + k * UW / 5
            box((0.22, 0.12, UH), (x + rng.uniform(-0.02, 0.02), fy, U0 + UH / 2), m["wood"], bevel=0.03)
        for zz in (U0 + 0.12, U0 + UH - 0.12):
            box((UW + 0.1, 0.13, 0.2), (0, fy, zz), m["wood"], bevel=0.03)
        for k in range(5):
            x0 = -UW / 2 + (k + 0.5) * UW / 5
            if fy < 0 and k in (1, 3):  # front window bays stay clear
                continue
            box((UW / 5 - 0.2, 0.13, 0.2), (x0, fy, U0 + UH * 0.5), m["wood"], bevel=0.03)
            if abs(x0) < 0.6:
                continue
            for s in (-1, 1):
                box((0.14, 0.1, UH * 0.62), (x0 + s * 0.3, fy, U0 + UH * 0.28), m["wood"], bevel=0.02, rot=(0, s * 0.62, 0))
    for fx in (-UW / 2 - 0.04, UW / 2 + 0.04):
        for k in range(5):
            box((0.12, 0.22, UH), (fx, -UD / 2 + k * UD / 4, U0 + UH / 2), m["wood"], bevel=0.03)
        for zz in (U0 + 0.12, U0 + UH - 0.12):
            box((0.13, UD + 0.1, 0.2), (fx, 0, zz), m["wood"], bevel=0.03)
    # upper windows
    for x in (-UW * 0.2, UW * 0.2):  # centred in bays 1 and 3
        cut(upper, arch_cutter(0.9, 1.35, 1.0, (x, -UD / 2, U0 + 0.75)))
        window(x, -UD / 2 - 0.05, U0 + 0.75, 0.9, 1.35)

    # ── gable ends (plaster with timber) and the tiled roof
    for sx in (-1, 1):
        gable_end(sx * UW / 2, UD / 2, TOP, RISE, 0.22, m["plaster"])
        box((0.14, 0.14, RISE * 0.85), (sx * (UW / 2 + 0.08), 0, TOP + RISE * 0.42), m["wood"], bevel=0.02)
        box((0.14, UD * 0.7, 0.16), (sx * (UW / 2 + 0.08), 0, TOP + RISE * 0.35), m["wood"], bevel=0.02)
        # small round attic window
        torus(0.32, 0.07, (sx * (UW / 2 + 0.1), 0, TOP + RISE * 0.55), m["wood_dark"], seg=20, rot=(0, math.pi / 2, 0))
        cyl(0.3, 0.05, (sx * (UW / 2 + 0.08), 0, TOP + RISE * 0.55), m["glass"], verts=20, rot=(0, math.pi / 2, 0))
    tile_roof(m["tile"], m["ridge"], m["wood_dark"])

    # ── chimney of stacked stones with a cap
    cx, cy = -UW * 0.28, UD * 0.18
    for k in range(9):
        box((0.78 + rng.uniform(-0.03, 0.03), 0.78, 0.36), (cx, cy, TOP + RISE * 0.35 + k * 0.36), m["stone" if k % 2 else "stone_light"], bevel=0.05, rot=(0, 0, rng.uniform(-0.04, 0.04)))
    box((1.0, 1.0, 0.16), (cx, cy, TOP + RISE * 0.35 + 9 * 0.36 + 0.05), m["stone_dark"], bevel=0.04)

    # ── climbing vine up the front corner
    for k in range(14):
        t = k / 13
        sphere(0.2 + rng.uniform(-0.05, 0.05), (W / 2 + 0.05 + rng.uniform(-0.05, 0.08), -D / 2 - 0.08, G0 + 0.3 + t * (GH + UH * 0.7)), m["leaf_green"], seg=8)

    # ── props: barrels, crates, potted plants
    for i, (bx, by) in enumerate(((W / 2 + 0.6, -D / 2 - 0.5), (W / 2 + 1.25, -D / 2 - 0.2))):
        prof = [(0.32, 0), (0.38, 0.25), (0.4, 0.45), (0.38, 0.65), (0.32, 0.9), (0.001, 0.9)]
        from kit import lathe

        lathe(prof, (bx, by, 0), m["wood"], 16)
        for zz in (0.18, 0.72):
            torus(0.375, 0.025, (bx, by, zz), m["iron"], seg=16)
    box((0.7, 0.7, 0.7), (-W / 2 - 0.6, -D / 2 - 0.4, 0.35), m["wood"], bevel=0.04, rot=(0, 0, 0.3))
    box((0.5, 0.5, 0.5), (-W / 2 - 0.55, -D / 2 - 0.45, 0.95), m["timber_dark" if False else "wood_dark"], bevel=0.035, rot=(0, 0, 0.8))
    for px in (dx - 1.05, dx + 0.95):
        cyl(0.22, 0.4, (px, -D / 2 - 0.55, 0.2), m["pot"], verts=12, r2=0.17)
        sphere(0.3, (px, -D / 2 - 0.55, 0.55), m["leaf_green"], seg=10)
        for k in range(3):
            a = k * 2.1
            sphere(0.07, (px + math.cos(a) * 0.18, -D / 2 - 0.55 + math.sin(a) * 0.18, 0.72), m["bloom_pink"], seg=8)

    export(os.path.join(OUT, "house-sample.glb"))


def anime_render(path, cam_loc, target, lens=40):
    """EEVEE render with cel shading, ink outlines and a soft sky, close to the game's look."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 960
    scene.view_settings.view_transform = "Standard"
    # cel materials: diffuse → shader-to-RGB → 3-step ramp tinted from shadow to light
    for mat in bpy.data.materials:
        base = mat.diffuse_color[:3]
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        if mat.name == "glow":
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (*base, 1)
            em.inputs["Strength"].default_value = 3
            nt.links.new(em.outputs[0], out.inputs[0])
            continue
        dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
        s2r = nt.nodes.new("ShaderNodeShaderToRGB")
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "CONSTANT"
        shade = [c * 0.55 for c in base]
        shade = (shade[0] * 0.85, shade[1] * 0.9, min(1, shade[2] * 1.35 + 0.02))  # cool lavender shadow
        ramp.color_ramp.elements[0].color = (*shade, 1)
        ramp.color_ramp.elements[1].position = 0.32
        ramp.color_ramp.elements[1].color = (*base, 1)
        mid = ramp.color_ramp.elements.new(0.75)
        mid.color = (*[min(1, c * 1.12 + 0.02) for c in base], 1)
        em = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(dif.outputs[0], s2r.inputs[0])
        nt.links.new(s2r.outputs[0], ramp.inputs[0])
        nt.links.new(ramp.outputs[0], em.inputs[0])
        nt.links.new(em.outputs[0], out.inputs[0])
    # ink outlines: an inverted hull on every mesh
    ink = bpy.data.materials.new("ink")
    ink.use_nodes = True
    ink.use_backface_culling = True
    ink.node_tree.nodes.clear()
    o_out = ink.node_tree.nodes.new("ShaderNodeOutputMaterial")
    o_em = ink.node_tree.nodes.new("ShaderNodeEmission")
    o_em.inputs["Color"].default_value = (*lin("#3a2a26"), 1)
    ink.node_tree.links.new(o_em.outputs[0], o_out.inputs[0])
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        o.data.materials.append(ink)
        sol = o.modifiers.new("outline", "SOLIDIFY")
        sol.thickness = 0.03
        sol.offset = 1
        sol.use_flip_normals = True
        sol.material_offset = len(o.data.materials) - 1
    # sun, sky and ground
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(52), math.radians(8), math.radians(-38)))
    bpy.context.active_object.data.energy = 4.0
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    wn = world.node_tree
    bg = wn.nodes["Background"]
    tc = wn.nodes.new("ShaderNodeTexCoord")
    sep = wn.nodes.new("ShaderNodeSeparateXYZ")
    sky = wn.nodes.new("ShaderNodeValToRGB")
    sky.color_ramp.elements[0].color = (*lin("#e4f2fb"), 1)  # pale horizon
    sky.color_ramp.elements[1].position = 0.45
    sky.color_ramp.elements[1].color = (*lin("#4f9fe6"), 1)  # deep zenith
    wn.links.new(tc.outputs["Generated"], sep.inputs[0])
    wn.links.new(sep.outputs["Z"], sky.inputs[0])
    wn.links.new(sky.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, 0))
    ground = bpy.context.active_object
    gm = material("ground", "#79b553")
    ground.data.materials.append(gm)
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.active_object
    shot(path, cam_loc, target, lens)


def shot(path, cam_loc, target, lens=40):
    cam = bpy.context.scene.camera
    cam.location = cam_loc
    cam.rotation_euler = (Vector(target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDER", path)


build()
anime_render(os.path.join(OUT, "house-sample-front.png"), (-6.5, -17.5, 6.0), (0.3, 0, 5.0))
shot(os.path.join(OUT, "house-sample-side.png"), (12.5, -12.5, 7.0), (0, 0, 4.8))
