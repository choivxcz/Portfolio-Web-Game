"""
The village and lake-town townhouse: a tall half-timbered house with a stone ground floor,
two jettied storeys, a steep flared tile roof, a dormer, shutters and ivy.

Run (from the repo root):
  blender -b --factory-startup --python tools/blender/townhouse.py -- public/models/blender [--preview]

Writes townhouse-red.glb and townhouse-blue.glb (the roof colour differs). The footprint is
6 x 5 m (front faces -Y in Blender, +Z in the game); the game scales each house to its width.
Every part carries a vertex colour (per-piece shade variation and grime), which tells the
game to light the model softly instead of with the cel ramp (src/world/scene/Models.tsx).
--preview also renders townhouse-preview.png: the house on a short street, softly lit.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import arch_cutter, box, cut, cyl, export, finish, lathe, lin, material, sphere, torus  # noqa: E402

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
PREVIEW = "--preview" in sys.argv
rng = random.Random(11)

W, D = 6.0, 5.0  # stone ground floor footprint
G0, GH = 0.3, 3.0
J1, F1H = 0.35, 2.7  # first jettied storey
J2, F2H = 0.3, 2.5  # second jettied storey
Z1 = G0 + GH
Z2 = Z1 + F1H
TOP = Z2 + F2H
W1, D1 = W + 2 * J1, D + 2 * J1
W2, D2 = W1 + 2 * J2, D1 + 2 * J2
PITCH, KICK = math.radians(54), math.radians(30)  # steep roof that flares out at the eaves
HK = W2 / 2 - 0.3  # where the flare starts (horizontal distance from the ridge)
EAVE, OH = 0.75, 0.55  # side eave overhang, front/back verge overhang
RISE = HK * math.tan(PITCH) + 0.3 * math.tan(KICK)
APEX = TOP + RISE


def roof_at(u):
    """Point on the roof profile `u` metres down the slope from the ridge: (h, z, angle)."""
    l1 = HK / math.cos(PITCH)
    if u <= l1:
        return u * math.cos(PITCH), APEX - u * math.sin(PITCH), PITCH
    zk = APEX - HK * math.tan(PITCH)
    return HK + (u - l1) * math.cos(KICK), zk - (u - l1) * math.sin(KICK), KICK


ROOF_LEN = HK / math.cos(PITCH) + (W2 / 2 + EAVE - HK) / math.cos(KICK)
assert abs(roof_at(ROOF_LEN)[0] - (W2 / 2 + EAVE)) < 1e-6


def z_roof(h):
    """Roof height at horizontal distance h from the ridge."""
    if h <= HK:
        return APEX - h * math.tan(PITCH)
    return APEX - HK * math.tan(PITCH) - (h - HK) * math.tan(KICK)


def mesh_object(name, bm, mat, smooth=False, bevel=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return finish(o, mat, bevel=bevel, smooth=smooth)


def add_box(bm, center, size, rot=Matrix.Identity(4)):
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(center) @ rot @ Matrix.Diagonal((*size, 1)))


def prism(points, extrude, mat, name="prism"):
    """A flat polygon (3D points, in order) thickened along `extrude`."""
    bm = bmesh.new()
    a = [bm.verts.new(p) for p in points]
    b = [bm.verts.new(Vector(p) + Vector(extrude)) for p in points]
    bm.faces.new(a)
    bm.faces.new(list(reversed(b)))
    n = len(points)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_object(name, bm, mat)


# ───────────────────────── stonework: flat coursed blocks split around openings
def hole_half_width(op, z):
    """Half-width of an opening (t, half_w, z0, spring, r) at height z; r=0 is square-topped."""
    _, hw, z0, spring, r = op
    if z < z0:
        return 0.0
    if z <= spring:
        return hw
    return math.sqrt(max(0.0, r * r - (z - spring) ** 2))


def stone_walls(mat, openings):
    """Coursed stones on all four walls; openings maps a wall index to arched holes in it."""
    bm = bmesh.new()
    course_h = 0.36
    sides = [((-W / 2, -D / 2), (W / 2, -D / 2), (0, -1)), ((W / 2, -D / 2), (W / 2, D / 2), (1, 0)), ((W / 2, D / 2), (-W / 2, D / 2), (0, 1)), ((-W / 2, D / 2), (-W / 2, -D / 2), (-1, 0))]
    for side_i, ((ax, ay), (bx, by), (nx, ny)) in enumerate(sides):
        length = math.hypot(bx - ax, by - ay)
        dx, dy = (bx - ax) / length, (by - ay) / length
        for c in range(int(GH / course_h)):
            z = G0 + c * course_h + course_h / 2
            t = (c % 2) * 0.3
            while t < length:
                w = min(rng.uniform(0.4, 0.85), length - t)
                if w < 0.15:
                    break
                pieces = [(t, t + w)]
                for op in openings.get(side_i, []):
                    hw = max(hole_half_width(op, z - course_h / 2), hole_half_width(op, z + course_h / 2))
                    if hw <= 0:
                        continue
                    h0, h1 = op[0] - hw, op[0] + hw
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
                    cx, cy = ax + dx * mid + nx * 0.04, ay + dy * mid + ny * 0.04
                    rot = Matrix.Rotation(math.atan2(dy, dx), 4, "Z")
                    add_box(bm, Vector((cx, cy, z + rng.uniform(-0.01, 0.01))), (b - a - 0.045, 0.18 + rng.uniform(-0.02, 0.02), course_h - 0.045), rot)
                t += w
    return mesh_object("stones", bm, mat)  # no bevel: ~300 stones per house, the mortar gaps read at game distance


def arch_voussoirs(cx, y, z0, w, h, mat, depth=0.3):
    """A ring of wedge stones, keystone and jambs round an arched opening facing -Y."""
    r = w / 2 + 0.16
    spring = z0 + h - w / 2
    bm = bmesh.new()
    n = 9
    for i in range(n):
        a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
        ri, ro = w / 2 + 0.02, r + 0.12
        pts = [(cx + math.cos(a) * rr, spring + math.sin(a) * rr) for a, rr in ((a0, ri), (a1, ri), (a1, ro), (a0, ro))]
        verts = [bm.verts.new((x, y - depth / 2, z)) for x, z in pts] + [bm.verts.new((x, y + depth / 2, z)) for x, z in pts]
        for f in ((0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
            bm.faces.new([verts[k] for k in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh_object("voussoirs", bm, mat, bevel=0.03)
    box((0.32, depth + 0.06, 0.44), (cx, y, spring + r - 0.02), mat, bevel=0.04)
    for s in (-1, 1):
        for k in range(int((spring - z0) / 0.4) + 1):
            zz = z0 + 0.2 + k * 0.4
            if zz > spring:
                break
            box((0.3 + (k % 2) * 0.1, depth, 0.36), (cx + s * (w / 2 + 0.17), y, zz), mat, bevel=0.03)


# ───────────────────────── one wall face, with timber framing and windows
class Face:
    """A wall face: centre (x, y), along-axis u, outward normal n, all horizontal."""

    def __init__(self, cx, cy, u, n, length):
        self.c, self.u, self.n, self.length = Vector((cx, cy, 0)), Vector((*u, 0)), Vector((*n, 0)), length
        self.rz = math.atan2(u[1], u[0])

    def p(self, along, z, out=0.0):
        return tuple(self.c + self.u * along + self.n * out + Vector((0, 0, z)))

    def box(self, size, along, z, out, mat, bevel=0.0, tilt=0.0):
        """size = (along the face, through it, up); tilt turns it within the face's plane."""
        return box(size, self.p(along, z, out), mat, bevel=bevel, rot=(0, tilt, self.rz))


def window(M, wall, f, along, z0, w, h, shutters=True, flowers=False):
    """A deep-set window: recess, dark frame, small panes, sill, plank shutters, flower box."""
    cutter = f.box((w, 0.6, h), along, z0 + h / 2, 0.1, M["glass"], bevel=0)
    cut(wall, cutter)
    f.box((w, 0.03, h), along, z0 + h / 2, -0.22, M["glass"], bevel=0)
    for dz in (0, h):
        f.box((w + 0.16, 0.12, 0.08), along, z0 + dz, -0.02, M["frame"])
    for s in (-1, 1):
        f.box((0.08, 0.12, h + 0.08), along + s * w / 2, z0 + h / 2, -0.02, M["frame"])
    f.box((0.045, 0.04, h), along, z0 + h / 2, -0.17, M["frame"], bevel=0)
    f.box((w, 0.04, 0.045), along, z0 + h * 0.6, -0.17, M["frame"], bevel=0)
    f.box((w + 0.34, 0.24, 0.08), along, z0 - 0.06, 0.08, M["timber"])
    if shutters:
        sw = w / 2 + 0.04
        for s in (-1, 1):
            sa = along + s * (w / 2 + 0.08 + sw / 2)
            for k in range(3):
                f.box((sw / 3 - 0.01, 0.05, h + 0.04), sa - sw / 3 + k * sw / 3, z0 + h / 2, 0.16, M["shutter"])
            for zz in (z0 + h * 0.18, z0 + h * 0.78):
                f.box((sw, 0.04, 0.07), sa, zz, 0.2, M["shutter_dark"])
    if flowers:
        f.box((w + 0.3, 0.32, 0.24), along, z0 - 0.2, 0.22, M["timber"])
        for k in range(7):
            a = along - (w + 0.1) / 2 + k * (w + 0.1) / 6
            sphere(0.12, f.p(a, z0 - 0.04 + rng.uniform(0, 0.05), 0.24), M["leaf"], seg=8)
            sphere(0.06, f.p(a + 0.04, z0 + 0.07 + rng.uniform(0, 0.06), 0.33), M[rng.choice(["bloom_gold", "bloom_white", "bloom_red"])], seg=8)


def timber_storey(M, wall, f, z0, h, window_bays, bays, flowers=()):
    """Sill, plate, posts, cross braces and windows across one storey of a face."""
    L = f.length
    f.box((L + 0.1, 0.16, 0.22), 0, z0 + 0.11, 0.05, M["timber"])
    f.box((L + 0.1, 0.16, 0.22), 0, z0 + h - 0.11, 0.05, M["timber"])
    bw = L / bays
    for k in range(bays + 1):
        f.box((0.2, 0.14, h), -L / 2 + k * bw, z0 + h / 2, 0.05, M["timber"])
    hi = h - 0.44
    for b in range(bays):
        uc = -L / 2 + (b + 0.5) * bw
        if b in window_bays:
            window(M, wall, f, uc, z0 + 0.6, min(0.72, bw - 0.4), min(1.3, h - 1.0), flowers=b in flowers)
            continue
        if b in (0, bays - 1):  # one long brace in each end bay, leaning in toward the middle
            ang = math.atan2(hi, bw - 0.2)
            ln = math.hypot(hi, bw - 0.2)
            f.box((ln, 0.12, 0.15), uc, z0 + h / 2, 0.06, M["timber"], tilt=(1 if b == 0 else -1) * ang)
        else:  # a stud and a rail at sill height elsewhere
            f.box((0.14, 0.12, h), uc, z0 + h / 2, 0.05, M["timber"])
            f.box((bw, 0.12, 0.14), uc, z0 + 0.55, 0.05, M["timber"])


# ───────────────────────── roof: overlapping tiles on a flared profile
def tile_roof(M):
    y0, y1 = -D2 / 2 - OH, D2 / 2 + OH
    tw, tl, step = 0.3, 0.44, 0.3
    for s in (-1, 1):
        bm = bmesh.new()
        u, row = ROOF_LEN - 0.12, 0
        while u > 0.15:
            h, z, a = roof_at(u)
            n = Vector((s * math.sin(a), 0, math.cos(a)))
            y = y0 + (row % 2) * tw / 2
            while y < y1 - 0.05:
                c = Vector((s * h, y + tw / 2, z)) + n * (0.09 + rng.uniform(-0.008, 0.008))
                # shingled: each tile a little shallower than the slope, so its lower edge rides up
                rot = Matrix.Rotation(s * (a - 0.06) + rng.uniform(-0.01, 0.01), 4, "Y") @ Matrix.Rotation(rng.uniform(-0.02, 0.02), 4, "Z")
                add_box(bm, c, (tl, tw - 0.02, 0.05), rot)
                y += tw
            u -= step
            row += 1
        mesh_object(f"tiles{s}", bm, M["tile"])
        # boarded deck under the tiles and barge boards along both verges
        for u0, u1 in ((0, HK / math.cos(PITCH)), (HK / math.cos(PITCH), ROOF_LEN)):
            h0, z0, a = roof_at(u0 + 1e-4)
            h1, z1, _ = roof_at(u1)
            box((u1 - u0 + 0.02, y1 - y0, 0.12), (s * (h0 + h1) / 2, 0, (z0 + z1) / 2), M["rafter"], bevel=0, rot=(0, s * a, 0))
            for vs in (-1, 1):
                bmid = Vector((s * (h0 + h1) / 2, vs * (D2 / 2 + OH + 0.04), (z0 + z1) / 2)) + Vector((s * math.sin(a), 0, math.cos(a))) * 0.1
                box((u1 - u0 + 0.05, 0.14, 0.4), tuple(bmid), M["timber"], bevel=0.03, rot=(0, s * a, 0))
        for k in range(int((y1 - y0) / 0.6) + 1):  # rafter tails under the eave
            h, z, a = roof_at(ROOF_LEN - 0.5)
            box((1.1, 0.12, 0.16), (s * h, y0 + 0.2 + k * 0.6, z - 0.15), M["rafter"], bevel=0.02, rot=(0, s * a, 0))
    cyl(0.17, y1 - y0 + 0.1, (0, 0, APEX + 0.12), M["tile_dark"], verts=12, rot=(math.pi / 2, 0, 0))


def gable(M, y, facing):
    """A gable-end wall following the roof profile, with its own timber frame and window."""
    pts = [(-W2 / 2, y, TOP), (-W2 / 2, y, z_roof(W2 / 2) - 0.12), (-HK, y, z_roof(HK) - 0.12), (0, y, APEX - 0.15), (HK, y, z_roof(HK) - 0.12), (W2 / 2, y, z_roof(W2 / 2) - 0.12), (W2 / 2, y, TOP)]
    g = prism(pts, (0, -facing * 0.3, 0), M["plaster"], "gable")
    f = Face(0, y, (1, 0) if facing < 0 else (-1, 0), (0, facing), W2)
    f.box((W2, 0.16, 0.22), 0, TOP + 0.11, 0.05, M["timber"])
    f.box((0.2, 0.14, RISE - 2.0), 0, TOP + 1.9 + (RISE - 2.0) / 2, 0.05, M["timber"])
    collar = 2 * (APEX - (TOP + 1.85)) / math.tan(PITCH)
    f.box((collar, 0.16, 0.2), 0, TOP + 1.85, 0.05, M["timber"])
    for s in (-1, 1):
        f.box((0.18, 0.14, 1.75), s * 1.0, TOP + 0.95, 0.05, M["timber"])
        ln = math.hypot(W2 / 2 - 1.3, 1.6)
        f.box((ln, 0.12, 0.15), s * (1.0 + (W2 / 2 - 1.3) / 2), TOP + 0.95, 0.06, M["timber"], tilt=s * math.atan2(1.6, W2 / 2 - 1.3))
        f.box((0.9, 0.12, 0.14), s * 0.42, TOP + 2.35, 0.06, M["timber"], tilt=-s * 0.9)
    if facing < 0:
        window(M, g, f, 0, TOP + 0.45, 0.8, 1.1, shutters=True, flowers=True)


def dormer(M, y):
    """A small gabled dormer on the +X slope, its window facing out."""
    xo, hw, top = 2.35, 0.8, TOP + 3.3
    zb = z_roof(xo) - 0.25
    body = box((1.7, hw * 2, top - zb + 0.6), (xo - 0.85, y, (top + zb - 0.6) / 2), M["plaster"], bevel=0.02)
    f = Face(xo, y, (0, 1), (1, 0), hw * 2)
    window(M, body, f, 0, zb + 0.35, 0.65, 0.9, shutters=False)
    for s in (-1, 1):
        f.box((0.16, 0.14, top - zb), s * (hw - 0.05), (top + zb) / 2, 0.04, M["timber"])
    f.box((hw * 2, 0.16, 0.18), 0, top - 0.08, 0.04, M["timber"])
    rise = 0.75
    prism([(xo, y - hw, top), (xo, y + hw, top), (xo, y, top + rise)], (-1.7, 0, 0), M["plaster"], "dormer_gable")
    a = math.atan2(rise, hw)
    sl = math.hypot(rise, hw) + 0.25
    for s in (-1, 1):
        c = (xo - 0.75, y + s * (hw + 0.25) / 2, top + rise / 2 - 0.05)
        box((2.1, sl, 0.12), c, M["tile"], bevel=0.02, rot=(-s * a, 0, 0))
        for k in range(5):  # tile courses
            t = (k + 0.5) / 5 - 0.5
            box((2.12, 0.04, 0.05), (c[0], c[1] - s * t * sl * math.cos(a), c[2] + t * sl * math.sin(a) + 0.08), M["tile_dark"], bevel=0, rot=(-s * a, 0, 0))
    box((0.14, 0.14, 0.14), (xo + 0.1, y, top + rise + 0.02), M["tile_dark"], bevel=0.02)


def ivy(M, path, density=6, spread=0.22, hang=0.0):
    """Clumps of ivy leaves along a path of points; `hang` drapes strands down from it."""
    pts = []
    for (ax, ay, az), (bx, by, bz) in zip(path, path[1:]):
        n = max(1, int(math.dist((ax, ay, az), (bx, by, bz)) * density))
        for i in range(n):
            t = i / n
            pts.append((ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t))
    for x, y, z in pts:
        drop = rng.uniform(0, hang) if hang else 0
        for k in range(1 + int(drop / 0.18)):
            zz = z - k * 0.18
            for _ in range(3):  # flat leaves at random angles, not balls
                p = (x + rng.uniform(-spread, spread), y + rng.uniform(-spread, spread) * 0.4, zz + rng.uniform(-spread, spread) * 0.6)
                leaf = sphere(rng.uniform(0.08, 0.12), p, M["leaf" if rng.random() < 0.55 else "leaf_light"], seg=4, scale=(1, 0.2, 0.75))
                leaf.rotation_euler = (rng.uniform(-0.8, 0.8), rng.uniform(-0.6, 0.6), rng.uniform(-1, 1))
            if rng.random() < 0.12:
                sphere(0.05, (x + rng.uniform(-spread, spread), y - 0.12, zz), M["bloom_gold"], seg=6)


def build(roof, roof_dark):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M = {
        "stone": material("stone", "#aaa397"),
        "stone_light": material("stone_light", "#c2baa9"),
        "mortar": material("mortar", "#6d675d"),
        "plaster": material("plaster", "#e3e0d5"),
        "timber": material("timber", "#4a3427"),
        "rafter": material("timber_rafter", "#33251d"),
        "frame": material("timber_frame", "#3a2a20"),
        "door": material("door", "#5b3e2c"),
        "iron": material("iron", "#2f2f35"),
        "tile": material("roof_tile", roof),
        "tile_dark": material("roof_tile_dark", roof_dark),
        "glass": material("glass", "#2d3b48"),
        "shutter": material("shutter", "#4d7a66"),
        "shutter_dark": material("shutter_dark", "#3b5f50"),
        "glow": material("glow", "#ffd98a"),
        "leaf": material("leaf_ivy", "#46702c"),
        "leaf_light": material("leaf_ivy_light", "#6b963a"),
        "bloom_gold": material("bloom_gold", "#f2d14a"),
        "bloom_white": material("bloom_white", "#f4efe2"),
        "bloom_red": material("bloom_red", "#c9493d"),
        "awning_a": material("awning_a", "#ebe6d6"),
        "awning_b": material("awning_b", "#5d8f72"),
        "pot": material("pot", "#a8613f"),
    }

    # ── ground floor: plinth, mortar core, coursed stone with a door, shop window, side window
    box((W + 0.4, D + 0.4, G0), (0, 0, G0 / 2), M["stone_light"], bevel=0.05)
    core = box((W - 0.05, D - 0.05, GH), (0, 0, G0 + GH / 2), M["mortar"], bevel=0)
    dx, wx = -1.45, 1.35
    stone_walls(M["stone"], {
        0: [(dx + W / 2, 0.98, G0, G0 + 1.9, 0.95), (wx + W / 2, 0.92, G0 + 0.6, G0 + 1.95, 0.92)],
        1: [(D / 2 + 0.4, 0.62, G0 + 0.8, G0 + 2.4, 0)],
    })
    cut(core, arch_cutter(1.25, 2.5, 1.2, (dx, -D / 2, G0)))
    arch_voussoirs(dx, -D / 2 - 0.06, G0, 1.25, 2.5, M["stone_light"])
    finish(arch_cutter(1.25, 2.5, 0.1, (dx, -D / 2 + 0.25, G0)), M["door"])
    for k in range(5):
        box((0.03, 0.04, 2.1), (dx - 0.5 + k * 0.25, -D / 2 + 0.19, G0 + 1.05), M["rafter"], bevel=0)
    for zz in (G0 + 0.45, G0 + 1.6):
        box((1.05, 0.05, 0.08), (dx, -D / 2 + 0.17, zz), M["iron"], bevel=0.01)
    for k in range(2):
        box((1.8 - k * 0.3, 0.5, 0.15), (dx, -D / 2 - 0.4 - (1 - k) * 0.25, 0.08 + k * 0.15), M["stone_light"], bevel=0.03)
    lx = dx + 1.2
    box((0.05, 0.4, 0.05), (lx, -D / 2 - 0.25, G0 + 2.45), M["iron"], bevel=0)
    cyl(0.15, 0.12, (lx, -D / 2 - 0.45, G0 + 2.25), M["iron"], verts=6, r2=0.02)
    cyl(0.11, 0.28, (lx, -D / 2 - 0.45, G0 + 2.05), M["glow"], verts=6, r2=0.09)
    # shop window under a striped awning
    cut(core, arch_cutter(1.5, 1.35, 1.2, (wx, -D / 2, G0 + 0.6)))
    arch_voussoirs(wx, -D / 2 - 0.06, G0 + 0.6, 1.5, 1.35, M["stone_light"], depth=0.24)
    finish(arch_cutter(1.5, 1.35, 0.03, (wx, -D / 2 + 0.2, G0 + 0.6)), M["glass"], smooth=False)
    box((0.05, 0.04, 1.3), (wx, -D / 2 + 0.17, G0 + 1.25), M["frame"], bevel=0)
    for k in range(7):
        box((0.3, 1.0, 0.04), (wx - 0.9 + k * 0.3, -D / 2 - 0.6, G0 + 2.55), M["awning_a" if k % 2 == 0 else "awning_b"], bevel=0.008, rot=(0.42, 0, 0))
        sphere(0.15, (wx - 0.9 + k * 0.3, -D / 2 - 1.05, G0 + 2.32), M["awning_a" if k % 2 == 0 else "awning_b"], seg=8, scale=(1, 0.25, 0.55))
    side = Face(W / 2 + 0.04, 0.4, (0, 1), (1, 0), D)
    window(M, core, side, 0, G0 + 0.8, 0.9, 1.5)

    # ── jettied storeys: beam ledges, joist ends, plaster, timber framing, windows
    for (w, d, z, j) in ((W1, D1, Z1, J1), (W2, D2, Z2, J2)):
        box((w + 0.1, d + 0.1, 0.24), (0, 0, z - 0.06), M["timber"], bevel=0.03)
        n = int(w / 0.45)
        for k in range(n):
            box((0.14, j + 0.2, 0.18), (-w / 2 + 0.25 + k * (w - 0.5) / (n - 1), -d / 2 + (j + 0.2) / 2 - 0.05, z - 0.25), M["rafter"], bevel=0)
        nd = int(d / 0.45)
        for k in range(nd):
            box((j + 0.2, 0.14, 0.18), (w / 2 - (j + 0.2) / 2 + 0.05, -d / 2 + 0.25 + k * (d - 0.5) / (nd - 1), z - 0.25), M["rafter"], bevel=0)
        for sx in (-1, 1):  # brackets under the front corners
            box((0.14, 0.14, 0.75), (sx * (w / 2 - 0.25), -d / 2 + 0.3, z - 0.45), M["timber"], bevel=0.02, rot=(-0.7, 0, 0))
    f1 = box((W1, D1, F1H), (0, 0, Z1 + F1H / 2), M["plaster"], bevel=0.02)
    f2 = box((W2, D2, F2H), (0, 0, Z2 + F2H / 2), M["plaster"], bevel=0.02)
    timber_storey(M, f1, Face(0, -D1 / 2, (1, 0), (0, -1), W1), Z1, F1H, (1, 4), 6, flowers=(1, 4))
    timber_storey(M, f1, Face(W1 / 2, 0, (0, 1), (1, 0), D1), Z1, F1H, (1, 3), 5)
    timber_storey(M, f2, Face(0, -D2 / 2, (1, 0), (0, -1), W2), Z2, F2H, (1, 3, 5), 7, flowers=(3,))
    timber_storey(M, f2, Face(W2 / 2, 0, (0, 1), (1, 0), D2), Z2, F2H, (1, 3), 5)
    for w, d, z, h in ((W1, D1, Z1, F1H), (W2, D2, Z2, F2H)):
        box((0.14, d + 0.1, 0.2), (-(w / 2 + 0.05), 0, z + h - 0.1), M["timber"], bevel=0.02)  # unseen left face: plate only
        box((0.2, 0.2, h), (-w / 2 - 0.02, d / 2 + 0.02, z + h / 2), M["timber"], bevel=0.02)

    # ── roof, gables, dormer, chimney
    gable(M, -D2 / 2, -1)
    gable(M, D2 / 2, 1)
    tile_roof(M)
    dormer(M, 0.9)
    cx, cy = -1.4, 1.6
    for k in range(int((APEX + 1.0 - TOP) / 0.34)):
        box((0.82 + rng.uniform(-0.03, 0.03), 0.82, 0.34), (cx, cy, TOP + 0.17 + k * 0.34), M["stone" if k % 2 else "stone_light"], bevel=0.03, rot=(0, 0, rng.uniform(-0.03, 0.03)))
    box((1.0, 1.0, 0.14), (cx, cy, APEX + 1.05), M["stone_light"], bevel=0.03)
    box((0.5, 0.5, 0.3), (cx, cy, APEX + 1.25), M["mortar"], bevel=0.02)

    # ── ivy: up the front corner, draped along the jetty beams
    ivy(M, [(W / 2 + 0.15, -D / 2 - 0.12, G0 + 0.2), (W / 2 + 0.15, -D / 2 - 0.12, Z1 - 0.2)], density=5)
    ivy(M, [(-W1 / 2 + 0.3, -D1 / 2 - 0.2, Z1 + 0.05), (-0.2, -D1 / 2 - 0.2, Z1 + 0.05)], density=5, hang=1.1)
    ivy(M, [(W2 / 2 + 0.2, -D2 / 2 + 0.5, Z2 + 0.05), (W2 / 2 + 0.2, 1.5, Z2 + 0.05)], density=4, hang=1.4)
    ivy(M, [(W1 / 2 + 0.2, -D1 / 2 - 0.15, Z1 + 0.1), (W1 / 2 + 0.2, -D1 / 2 - 0.15, Z2 - 0.2)], density=5)

    # ── props: barrels, a crate, potted shrubs
    for bx, by in ((W / 2 + 0.6, -D / 2 - 0.5), (W / 2 + 1.25, -D / 2 - 0.15)):
        lathe([(0.32, 0), (0.38, 0.25), (0.4, 0.45), (0.38, 0.65), (0.32, 0.9), (0.001, 0.9)], (bx, by, 0), M["door"], 16)
        for zz in (0.18, 0.72):
            torus(0.375, 0.025, (bx, by, zz), M["iron"], seg=16)
    box((0.7, 0.7, 0.7), (-W / 2 - 0.5, -D / 2 - 0.4, 0.35), M["door"], bevel=0.03, rot=(0, 0, 0.3))
    for px in (dx - 1.0, dx + 0.95):
        cyl(0.22, 0.4, (px, -D / 2 - 0.55, 0.2), M["pot"], verts=12, r2=0.17)
        sphere(0.3, (px, -D / 2 - 0.55, 0.6), M["leaf"], seg=10)


# ───────────────────────── per-piece colour variation and grime, as a "Col" colour attribute
TINT = {"roof_tile": (0.14, 0.0), "stone": (0.12, 0.1), "stone_light": (0.1, 0.1), "timber": (0.1, 0.0), "plaster": (0.03, 0.2), "leaf_ivy": (0.18, 0.0), "leaf_ivy_light": (0.18, 0.0), "shutter": (0.08, 0.0)}


def tint(o, spread, grime):
    """Give each connected piece of `o` its own shade; darken toward the bottom by `grime`."""
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    lay = bm.loops.layers.color.new("Col")
    mw = o.matrix_world
    zs = [(mw @ v.co).z for v in bm.verts]
    zlo, zhi = min(zs), max(zs)
    bm.faces.ensure_lookup_table()
    seen = set()
    for f0 in bm.faces:
        if f0.index in seen:
            continue
        island, stack = [], [f0]
        seen.add(f0.index)
        while stack:  # walk one connected piece (a tile, a stone, a beam)
            f = stack.pop()
            island.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g.index not in seen:
                        seen.add(g.index)
                        stack.append(g)
        k = 1 + rng.uniform(-spread, spread)
        hue = (1 + rng.uniform(-spread, spread) * 0.3, 1.0, 1 + rng.uniform(-spread, spread) * 0.3)
        for f in island:
            for lp in f.loops:
                z = (mw @ lp.vert.co).z
                dirt = 1 - grime * max(0.0, 1 - (z - zlo) / max(0.01, (zhi - zlo) * 0.5))
                lp[lay] = (min(1, k * hue[0] * dirt), min(1, k * dirt), min(1, k * hue[2] * dirt), 1)
    bm.to_mesh(me)
    bm.free()
    me.color_attributes.active_color = me.color_attributes["Col"]


def soft_render_setup():
    """Principled materials × vertex colour, sun + sky light, soft shadows, no outlines."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 800
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Punchy", "Punchy"):
        try:
            scene.view_settings.look = look
            break
        except TypeError:
            pass
    for attr, val in (("use_raytracing", True), ("taa_render_samples", 64)):
        if hasattr(scene.eevee, attr):
            setattr(scene.eevee, attr, val)
    for mat in bpy.data.materials:
        base = mat.diffuse_color[:3]
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        if mat.name == "glow":
            em = nt.nodes.new("ShaderNodeEmission")
            em.inputs["Color"].default_value = (*base, 1)
            em.inputs["Strength"].default_value = 6
            nt.links.new(em.outputs[0], out.inputs[0])
            continue
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        col = nt.nodes.new("ShaderNodeVertexColor")
        col.layer_name = "Col"
        mul = nt.nodes.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = base
        nt.links.new(col.outputs["Color"], mul.inputs[0])
        nt.links.new(mul.outputs[0], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.12 if mat.name == "glass" else 0.82
        if "leaf" in mat.name:
            bsdf.inputs["Subsurface Weight"].default_value = 0.15
        nt.links.new(bsdf.outputs[0], out.inputs[0])
    sun_dir = Vector((-0.55, 1.0, -1.15)).normalized()  # light travels from front-right, high
    bpy.ops.object.light_add(type="SUN")
    sun = bpy.context.active_object
    sun.rotation_euler = sun_dir.to_track_quat("-Z", "Y").to_euler()
    sun.data.energy = 4.2
    sun.data.color = lin("#fff1dc")
    sun.data.angle = math.radians(2.5)
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    wn = world.node_tree
    bg = wn.nodes["Background"]
    tc = wn.nodes.new("ShaderNodeTexCoord")
    sep = wn.nodes.new("ShaderNodeSeparateXYZ")
    sky = wn.nodes.new("ShaderNodeValToRGB")
    sky.color_ramp.elements[0].color = (*lin("#cfe6f7"), 1)
    sky.color_ramp.elements[1].position = 0.5
    sky.color_ramp.elements[1].color = (*lin("#2f7fd6"), 1)
    wn.links.new(tc.outputs["Generated"], sep.inputs[0])
    wn.links.new(sep.outputs["Z"], sky.inputs[0])
    wn.links.new(sky.outputs[0], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.1
    # paved street with grass beyond (plain Principled, no vertex colour)
    bpy.ops.mesh.primitive_plane_add(size=600, location=(0, 0, -0.01))
    g = material("grass", "#5f8f3e")
    bpy.context.active_object.data.materials.append(g)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -12, 0.0))
    street = bpy.context.active_object
    street.scale = (60, 16, 1)
    sm = material("street", "#a59d8e")
    street.data.materials.append(sm)
    for mat in (g, sm):
        mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.active_object


def neighbours():
    """Linked copies of the house, mirrored and set back, so the sample reads as a street."""
    house = [o for o in bpy.data.objects if o.type == "MESH"]
    for off, mirror, ry in (((-8.6, 0.6, 0), -1, 0.0), ((-17.0, 1.4, 0), 1, 0.06)):
        for o in house:
            c = o.copy()
            bpy.context.collection.objects.link(c)
            c.matrix_world = Matrix.Translation(off) @ Matrix.Rotation(ry, 4, "Z") @ Matrix.Diagonal((mirror, 1, 1, 1)) @ o.matrix_world


def shot(path, cam_loc, target, lens):
    cam = bpy.context.scene.camera
    cam.location = cam_loc
    cam.rotation_euler = (Vector(target) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDER", path)


for name, roof, roof_dark in (("townhouse-red", "#b65a3c", "#8f4430"), ("townhouse-blue", "#56758c", "#3f5869")):
    build(roof, roof_dark)
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        tint(o, *TINT.get(o.data.materials[0].name, (0.05, 0.0)))
    export(os.path.join(OUT, f"{name}.glb"), export_vertex_color="ACTIVE", export_texcoords=False)
if PREVIEW:  # the blue house, on a short street
    neighbours()
    soft_render_setup()
    shot(os.path.join(OUT, "townhouse-preview.png"), (6.0, -19.0, 9.0), (-7.5, 0, 5.2), 24)
