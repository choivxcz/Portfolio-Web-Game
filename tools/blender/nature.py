"""
Builds stylized pines, bushes and boulders in Blender for scattering across the world.

Run (from the repo root):
  blender -b --factory-startup --python tools/blender/nature.py -- public/models/blender [--preview]

Writes pine-a.glb, pine-b.glb, bush.glb, bush-flowers.glb, boulder-a/b/c.glb. The game
scales each to a target height (src/world/scene/Models.tsx MODELS), so sizes here are only
proportions. Foliage materials are named "leaf_*": the game then sways them in the wind,
lights them softly as one volume and lets the sun glow through them. Boulder materials avoid
the word "rock" (the game would brighten them).
"""
import math
import os
import random
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import cyl, export, finish, material, preview, reset  # noqa: E402

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "."
PREVIEW = "--preview" in sys.argv


def blob(r, loc, mat, rng, rough=0.18, subdiv=2, squash=1.0, flat=False):
    """A lumpy sphere: an icosphere with each vertex pushed in or out a little."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=r, location=loc)
    o = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(o.data)
    for v in bm.verts:
        k = 1 + (rng.random() - 0.5) * 2 * rough
        v.co.x *= k
        v.co.y *= k
        v.co.z *= k * squash
    bm.to_mesh(o.data)
    bm.free()
    return finish(o, mat, smooth=not flat)


def pine(name, tiers, seed):
    """Stacked, drooping skirts of needles on a straight trunk."""
    reset()
    rng = random.Random(seed)
    trunk = material("bark", "#6b4a33")
    needles = material("leaf_needles", "#2f6f47")
    tips = material("leaf_needles_light", "#4f9a5c")
    cyl(0.28, 3.0, (0, 0, 1.5), trunk, verts=10, r2=0.18)
    h = 1.4
    for i in range(tiers):
        t = i / (tiers - 1)
        r = 2.4 * (1 - t * 0.78)
        z = 1.6 + i * h * (1 - t * 0.25)
        # a drooping skirt: wide at the bottom edge, gathered at the top, scalloped rim
        bpy.ops.mesh.primitive_cone_add(vertices=14, radius1=r, radius2=r * 0.12, depth=h * 1.45, location=(0, 0, z + h * 0.5))
        o = bpy.context.active_object
        bm = bmesh.new()
        bm.from_mesh(o.data)
        for v in bm.verts:
            if v.co.z < 0:  # rim: alternate points droop, like branch tips
                a = math.atan2(v.co.y, v.co.x)
                v.co.z -= 0.25 * (0.5 + 0.5 * math.cos(a * 7 + rng.random()))
        bm.to_mesh(o.data)
        bm.free()
        o.rotation_euler[2] = rng.random() * math.tau
        finish(o, needles if i % 2 == 0 else tips)
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.35, radius2=0.0, depth=1.1, location=(0, 0, 1.6 + tiers * h * 0.82 + 0.6))
    finish(bpy.context.active_object, tips)
    export(os.path.join(OUT, f"{name}.glb"))
    if PREVIEW:
        preview(os.path.join(OUT, f"{name}-preview.png"), (-9, -11, 6), (0, 0, 4.5))


def bush(name, flowers, seed):
    """A rounded cluster of leafy lumps, optionally dotted with blossoms."""
    reset()
    rng = random.Random(seed)
    leaf = material("leaf_bush", "#3f8a3f")
    light = material("leaf_bush_light", "#6fb24e")
    blob(0.9, (0, 0, 0.75), leaf, rng, squash=0.85)
    for k in range(6):
        a = k / 6 * math.tau + rng.random() * 0.4
        d = 0.65 + rng.random() * 0.2
        blob(0.55 + rng.random() * 0.2, (math.cos(a) * d, math.sin(a) * d, 0.55 + rng.random() * 0.35), light if k % 2 else leaf, rng, squash=0.85)
    if flowers:
        petals = [material("bloom_pink", "#f59ac8"), material("bloom_white", "#fff6e8"), material("bloom_gold", "#ffd24a")]
        for k in range(22):
            a = rng.random() * math.tau
            el = rng.uniform(0.15, 1.2)
            r = 1.05
            p = (math.cos(a) * math.cos(el) * r * 1.05, math.sin(a) * math.cos(el) * r * 1.05, 0.7 + math.sin(el) * r * 0.85)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.11, location=p)
            finish(bpy.context.active_object, petals[k % 3], smooth=False)
    export(os.path.join(OUT, f"{name}.glb"))
    if PREVIEW:
        preview(os.path.join(OUT, f"{name}-preview.png"), (-3.5, -4.5, 2.6), (0, 0, 0.8))


def boulder(name, seed):
    """A faceted, flattened boulder with a mossy cap."""
    reset()
    rng = random.Random(seed)
    stone = material("boulder", "#b3adb8")
    moss = material("moss_cap", "#6f9a4e")
    parts = [blob(1.0, (0, 0, 0.55), stone, rng, rough=0.28, subdiv=2, squash=0.65, flat=True)]
    if rng.random() < 0.6:
        parts.append(blob(0.45, (0.95, 0.35, 0.28), stone, rng, rough=0.3, subdiv=1, squash=0.7, flat=True))
    # moss grows on the facets that face the sky
    for o in parts:
        o.data.materials.append(moss)
        for f in o.data.polygons:
            if f.normal.z > 0.62:
                f.material_index = 1
    export(os.path.join(OUT, f"{name}.glb"))
    if PREVIEW:
        preview(os.path.join(OUT, f"{name}-preview.png"), (-3.2, -4, 2.4), (0, 0, 0.5))


pine("pine-a", 5, 1)
pine("pine-b", 6, 2)
bush("bush", False, 3)
bush("bush-flowers", True, 4)
boulder("boulder-a", 5)
boulder("boulder-b", 6)
boulder("boulder-c", 7)
