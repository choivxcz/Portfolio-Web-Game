"""
Shared modelling helpers for the Blender asset scripts in this folder.

Conventions every script follows:
- metres; the front of a model faces -Y in Blender (the glTF exporter turns it into +Z,
  the front the game expects);
- materials are flat colours; the game redraws them with its cel shading. Names matter:
  "glow" is drawn unlit (lamps, crystals); names containing "leaf", "flower" or "pine"
  would be treated as foliage, and "rock" gets brightened, so avoid them for buildings;
- `export()` joins objects per material, so each asset loads as a handful of meshes.
"""
import math
import os

import bmesh
import bpy
import mathutils


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def lin(hex_rgb):
    """sRGB hex to linear RGB (Blender colours are linear)."""
    c = [int(hex_rgb[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]


def material(name, hex_rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*lin(hex_rgb), 1)
    bsdf.inputs["Roughness"].default_value = 0.85
    m.diffuse_color = (*lin(hex_rgb), 1)  # what the Workbench preview shows
    return m


def palette(**extra):
    """The shared building palette, plus any extra name=hex pairs."""
    base = {
        "stone": "#e6dfd0",
        "stone_warm": "#d8ccb5",
        "stone_dark": "#a9a091",
        "plaster": "#f3ecdf",
        "wood": "#5d4130",
        "door": "#7a4b2c",
        "roof_teal": "#4a8c84",
        "roof_red": "#d0663f",
        "glass": "#3b4a63",
        "gold": "#efc463",
        "glow": "#ffe39a",
        "rail": "#f2e8d2",
    }
    base.update(extra)
    return {k: material(k, v) for k, v in base.items()}


def finish(o, mat, bevel=0.0, segments=2, smooth=True):
    o.data.materials.clear()
    o.data.materials.append(mat)
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = segments
        b.limit_method = "ANGLE"
    if smooth:
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
        o.select_set(False)
    return o


def box(size, loc, mat, bevel=0.03, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, mat, bevel)


def cyl(r, h, loc, mat, verts=24, r2=None, bevel=0.0, rot=(0, 0, 0)):
    """A cylinder (or a cone/frustum when r2 is given), centred on loc."""
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r2, depth=h, location=loc, rotation=rot)
    return finish(bpy.context.active_object, mat, bevel)


def sphere(r, loc, mat, seg=12, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=max(4, seg // 2), radius=r, location=loc)
    o = bpy.context.active_object
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, mat)


def torus(R, r, loc, mat, seg=32, rot=(0, 0, 0), minor_seg=8):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=seg, minor_segments=minor_seg, location=loc, rotation=rot)
    return finish(bpy.context.active_object, mat)


def lathe(profile, loc, mat, segments=32, smooth=True):
    """A solid of revolution around Z from (radius, z) pairs, bottom to top."""
    verts, faces = [], []
    n = len(profile)
    for i in range(segments):
        a = i / segments * math.tau
        for r, z in profile:
            verts.append((math.cos(a) * r, math.sin(a) * r, z))
    for i in range(segments):
        j = (i + 1) % segments
        for k in range(n - 1):
            faces.append((i * n + k, j * n + k, j * n + k + 1, i * n + k + 1))
    mesh = bpy.data.meshes.new("lathe")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    o = bpy.data.objects.new("lathe", mesh)
    bpy.context.collection.objects.link(o)
    o.location = loc
    return finish(o, mat, smooth=smooth)


def dome(r, rise, loc, mat, segments=32, rings=10):
    """A half-dome: radius r at its base (z = loc z), height rise."""
    prof = [(r * math.cos(t / rings * math.pi / 2), rise * math.sin(t / rings * math.pi / 2)) for t in range(rings + 1)]
    prof[-1] = (0.001, rise)
    return lathe(prof, loc, mat, segments)


def ribs(r, rise, loc, mat, count, thick=0.08, segments=32, phase=0.0):
    """Gold ribs running from a dome's rim up to its crown."""
    for i in range(count):
        a = phase + i / count * math.tau
        pts = []
        for t in range(13):
            u = t / 12 * math.pi / 2
            pts.append(mathutils.Vector((math.cos(a) * r * math.cos(u) * 1.01, math.sin(a) * r * math.cos(u) * 1.01, rise * math.sin(u) * 1.01)))
        curve = bpy.data.curves.new("rib", "CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = thick
        curve.bevel_resolution = 2
        sp = curve.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, v in zip(sp.points, pts):
            p.co = (v.x, v.y, v.z, 1)
        o = bpy.data.objects.new("rib", curve)
        bpy.context.collection.objects.link(o)
        o.location = loc
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.convert(target="MESH")
        o.select_set(False)
        finish(o, mat)


def cut(target, cutter):
    """Boolean-subtract `cutter` from `target`, then delete the cutter."""
    m = target.modifiers.new("cut", "BOOLEAN")
    m.operation = "DIFFERENCE"
    m.solver = "EXACT"
    m.use_self = True  # cutters are often several overlapping shapes
    m.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def arch_cutter(w, h, depth, loc, rot_z=0.0):
    """A round-topped shape (box + half-cylinder) with its bottom centre at loc, facing ±Y (rot_z turns it)."""
    x, y, z = loc
    straight = max(0.01, h - w / 2)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, straight / 2))
    a = bpy.context.active_object
    a.scale = (w, depth, straight)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=w / 2, depth=depth, location=(0, 0, straight), rotation=(math.pi / 2, 0, 0))
    a.select_set(True)
    bpy.context.view_layer.objects.active = a
    bpy.ops.object.join()
    a.rotation_euler = (0, 0, rot_z)
    a.location = (x, y, z)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return a


def arch_frame(w, h, depth, loc, mat, border=0.18, rot_z=0.0):
    """A carved stone arch ring: an arch shape with a smaller one cut out of it."""
    x, y, z = loc
    frame = finish(arch_cutter(w + border * 2, h + border, depth, (x, y, z - 0.001), rot_z), mat)
    cut(frame, arch_cutter(w, h, depth * 4, (x, y, z), rot_z))
    return frame


def gable_end(x, half_depth, z, rise, thick, mat):
    """A triangular wall at x: base from -half_depth to +half_depth in Y at height z, apex at z + rise."""
    t = thick / 2
    verts = [(x - t, -half_depth, z), (x - t, half_depth, z), (x - t, 0, z + rise), (x + t, -half_depth, z), (x + t, half_depth, z), (x + t, 0, z + rise)]
    faces = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    return _mesh(verts, faces, mat)


def pediment(y, half_w, z, rise, thick, mat):
    """A triangular wall facing ±Y at y: base from -half_w to +half_w in X at height z."""
    t = thick / 2
    verts = [(-half_w, y - t, z), (half_w, y - t, z), (0, y - t, z + rise), (-half_w, y + t, z), (half_w, y + t, z), (0, y + t, z + rise)]
    faces = [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)]
    return _mesh(verts, faces, mat)


def _mesh(verts, faces, mat):
    mesh = bpy.data.meshes.new("mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    o = bpy.data.objects.new("mesh", mesh)
    bpy.context.collection.objects.link(o)
    return finish(o, mat, smooth=False)


def tiled_slope(mat, length_x, run, rise, side, y0, z0, overhang=0.5, rows=9, x0=0.0, ridge_along_y=False):
    """
    One roof slope of overlapping tile rows, from the eave (y0 + side*run) up to the ridge (y0).
    The ridge runs along X; with ridge_along_y the roof is turned a quarter, so the ridge runs
    along Y and the slope falls toward x0 + side*run instead (y0/x0 swap roles).
    """
    ang = math.atan2(rise, run)
    slope_len = math.hypot(run, rise) + overhang
    row_len = slope_len / rows
    for i in range(rows):
        t = (i + 0.5) / rows
        d = slope_len * (1 - t) - overhang
        across = y0 + side * d * math.cos(ang)
        z = z0 + rise - d * math.sin(ang)
        if ridge_along_y:
            box((row_len * 1.35, length_x, 0.14), (across, x0, z + 0.05), mat, bevel=0.05, rot=(0, side * (ang + 0.08), 0))
        else:
            box((length_x, row_len * 1.35, 0.14), (x0, across, z + 0.05), mat, bevel=0.05, rot=(-side * (ang + 0.08), 0, 0))


def tiled_cone(r, h, loc, mat, rows=8, verts=24):
    """A conical roof built from stacked, slightly flared rings, like rows of tiles."""
    x, y, z = loc
    for i in range(rows):
        t0, t1 = i / rows, (i + 1) / rows
        r0, r1 = r * (1 - t0), r * (1 - t1)
        seg_h = h / rows
        cyl(r0 + 0.06, seg_h * 1.25, (x, y, z + seg_h * (i + 0.5)), mat, verts=verts, r2=r1, bevel=0.0)
    cyl(r / rows + 0.05, h / rows, (x, y, z + h - h / rows / 2), mat, verts=verts, r2=0.01)


def column(r, h, loc, mats, fluted=True):
    """A classical column: square plinth, moulded base, (fluted) shaft, capital and abacus."""
    x, y, z = loc
    box((r * 2.9, r * 2.9, r * 0.5), (x, y, z + r * 0.25), mats["stone_warm"], bevel=0.04)
    lathe([(r * 1.35, r * 0.5), (r * 1.3, r * 0.68), (r * 1.1, r * 0.8), (r * 1.15, r * 0.95), (r, r * 1.05), (r, r * 1.1)], (x, y, z), mats["stone"], 20)
    shaft = cyl(r * 0.94, h - r * 2.6, (x, y, z + r * 1.1 + (h - r * 2.6) / 2), mats["stone"], verts=24, r2=r * 0.86)
    if fluted:
        for k in range(12):
            a = k / 12 * math.tau
            box((0.05, 0.05, h - r * 3.0), (x + math.cos(a) * r * 0.9, y + math.sin(a) * r * 0.9, z + r * 1.1 + (h - r * 2.6) / 2), mats["stone_warm"], bevel=0, rot=(0, 0, a))
    lathe([(r * 0.86, h - r * 1.5), (r * 1.05, h - r * 1.2), (r * 1.3, h - r * 0.75), (r * 1.3, h - r * 0.6)], (x, y, z), mats["stone"], 20)
    box((r * 2.8, r * 2.8, r * 0.6), (x, y, z + h - r * 0.3), mats["stone_warm"], bevel=0.04)
    return shaft


def stairs(width, depth_each, rise_each, count, loc, mat, facing=-1):
    """Steps descending toward `facing` (±Y) from loc (top step's back edge)."""
    x, y, z = loc
    for i in range(count):
        box((width, depth_each * (i + 1), rise_each), (x, y + facing * depth_each * (i + 1) / 2, z - rise_each * (i + 0.5)), mat, bevel=0.03)


def bake_ao(strength, distance=1.2, samples=24):
    """Bake ambient occlusion into every mesh's "Col" vertex colours (multiplied in), so creases,
    eaves, window reveals and the ground line darken at no runtime cost. Needs tint() colours."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    if scene.world is None:
        scene.world = bpy.data.worlds.new("bake")
    scene.world.light_settings.distance = distance
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and "Col" in o.data.color_attributes]
    if not meshes:
        return
    for o in meshes:
        attrs = o.data.color_attributes
        attrs.active_color = attrs.get("AO") or attrs.new("AO", "FLOAT_COLOR", "CORNER")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.bake(type="AO", target="VERTEX_COLORS")
    for o in meshes:
        attrs = o.data.color_attributes
        col, ao = attrs["Col"], attrs["AO"]
        assert col.domain == ao.domain == "CORNER", (o.name, col.domain)
        out = []
        for c, a in zip(col.data, ao.data):
            k = 1 - strength * (1 - a.color[0])
            r, g, b, _ = c.color
            out.append((r * k, g * k, b * k))
        # open, unoccluded faces keep the material's own colour (it was tuned without vertex
        # colours): rescale so the brightest tenth sits at 1, leaving only the darkening in creases
        peaks = sorted(max(v) for v in out)
        lift = 1 / max(peaks[int(len(peaks) * 0.9)], 1e-3)
        for c, v in zip(col.data, out):
            c.color = (min(1, v[0] * lift), min(1, v[1] * lift), min(1, v[2] * lift), 1)
        attrs.remove(ao)
        use_colors(o.data)


def export(path, ao=0.0, **gltf_options):
    """Join objects that share a material, then write a .glb (extra glTF exporter options pass through).
    ao > 0 bakes ambient occlusion of that strength into the vertex colours after the join.
    Then compress for the web (the game unpacks it, Models.tsx toFloat):
      npx @gltf-transform/cli@4 meshopt <file>.glb <file>.glb"""
    by_mat = {}
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.data.materials:
            by_mat.setdefault(o.data.materials[0].name, []).append(o)
    # bake modifiers first: a join keeps only the active object's, and would bevel everything
    bpy.ops.object.select_all(action="DESELECT")
    for objs in by_mat.values():
        for o in objs:
            o.select_set(True)
    bpy.context.view_layer.objects.active = next(iter(by_mat.values()))[0]
    bpy.ops.object.convert(target="MESH")
    for objs in by_mat.values():
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        if len(objs) > 1:
            bpy.ops.object.join()
    if ao > 0:
        bake_ao(ao)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=True, **gltf_options)
    print("WROTE", path)


def preview(path, cam_loc, target, size=(900, 700)):
    """A quick Workbench render, for checking a model."""
    scene = bpy.context.scene
    bpy.ops.object.camera_add(location=cam_loc)
    cam = bpy.context.active_object
    cam.rotation_euler = (mathutils.Vector(target) - mathutils.Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 32
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.show_cavity = True
    scene.display.shading.show_object_outline = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    print("PREVIEW", path)


# ───────────────────────── baked per-piece colour: the game lights such models softly
def tint(o, spread, grime, rng):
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
    use_colors(me)


def use_colors(me):
    """Make "Col" the active and the render colour attribute: the glTF exporter (Blender 5)
    writes the render one, and exports plain white when it is unset."""
    attrs = me.color_attributes
    attrs.active_color = attrs["Col"]
    attrs.render_color_index = attrs.active_color_index


def tint_all(spreads, rng, default=(0.05, 0.0)):
    """Tint every mesh by its material: spreads maps a material name to (spread, grime)."""
    for o in [o for o in bpy.data.objects if o.type == "MESH"]:
        tint(o, *spreads.get(o.data.materials[0].name, default), rng)
