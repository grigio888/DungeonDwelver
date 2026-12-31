"""Makes the mage's staff from the imported one: 1.5 m, 3,000 triangles, wood, green vines and a cut blue gem.

blender -b --factory-startup staff_original.blend --python build_staff.py
Writes staff.blend and staff_color.png next to this file.
"""
import bpy, bmesh, collections, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_staff/"
HEIGHT, BUDGET, WOOD_SHARE, SIDES, TEX = 1.5, 3000, .47, 8, 1024
GRIP, SLIM_TO, FULL_FROM = .0150, .99, 1.17      # shaft radius for her hand; thin up to here, untouched from here
src = bpy.data.objects["magic crystal staff 3d model"]


def srgb(r, g, b):
    return tuple((c / 255 / 12.92 if c / 255 <= .04045 else ((c / 255 + .055) / 1.055) ** 2.4) for c in (r, g, b)) + (1,)


def split(me):
    """Loose pieces, biggest first: 0 is the wood, the last one is the crystal, the rest are vines."""
    nb = collections.defaultdict(list)
    for e in me.edges:
        a, b = e.vertices
        nb[a].append(b), nb[b].append(a)
    left, parts = set(range(len(me.vertices))), []
    while left:
        st = [left.pop()]
        c = [st[0]]
        while st:
            for j in nb[st.pop()]:
                if j in left:
                    left.remove(j), st.append(j), c.append(j)
        parts.append(c)
    return sorted(parts, key=len, reverse=True)


def piece(me, verts, k, name):
    keep, idx = sorted(verts), {}
    for i, v in enumerate(keep):
        idx[v] = i
    m = bpy.data.meshes.new(name)
    m.from_pydata([me.vertices[v].co * k for v in keep], [], [tuple(idx[v] for v in p.vertices) for p in me.polygons if p.vertices[0] in idx])
    return m


def tris(m):
    m.calc_loop_triangles()
    return len(m.loop_triangles)


def tree(m):
    return BVHTree.FromPolygons([v.co.copy() for v in m.vertices], [tuple(p.vertices) for p in m.polygons])


def cut(m, target):
    """Removes detail until at most `target` triangles are left."""
    o = bpy.data.objects.new("_cut", m)
    bpy.context.scene.collection.objects.link(o)
    d = o.modifiers.new("d", "DECIMATE")
    d.use_collapse_triangulate = True
    d.ratio = target / tris(m)
    for _ in range(12):
        n = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        if tris(n) <= target:
            break
        d.ratio *= .995 * target / tris(n)
        bpy.context.view_layer.update()
    bpy.data.objects.remove(o)
    return n


def mend(m):
    """The imported vines have one stray flap and open ends: removes the flap and closes every end."""
    bm = bmesh.new()
    bm.from_mesh(m)
    flaps = {f for e in bm.edges if len(e.link_faces) > 2 for f in e.link_faces if any(x.is_boundary for x in f.edges)}
    bmesh.ops.delete(bm, geom=list(flaps), context="FACES")
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bad = sum(not e.is_manifold for e in bm.edges)
    bm.to_mesh(m)
    bm.free()
    return dict(flap_faces=len(flaps), still_open_edges=bad)


def drop_buried(m, wood, deep=.0015):
    """Throws away vine faces that sit inside the wood, where nobody can see them."""
    t = tree(wood)

    def inside(p):
        at, n, _, d = t.find_nearest(p)
        return (p - at).dot(n) < 0 and d > deep
    bm = bmesh.new()
    bm.from_mesh(m)
    gone = [f for f in bm.faces if all(inside(v.co) for v in f.verts)]
    n = len(gone)
    bmesh.ops.delete(bm, geom=gone, context="FACES")
    bm.to_mesh(m)
    bm.free()
    return n


def gem(m):
    """The same outline as the crystal, but with straight cut faces."""
    co = np.array([v.co for v in m.vertices])
    t, lo, hi = tree(m), co[:, 2].min(), co[:, 2].max()
    top, low = co[co[:, 2].argmax()], co[co[:, 2].argmin()]
    axis = lambda f: Vector(low + (top - low) * f) * (1 - math.sin(math.pi * f)) + Vector((*((co.min(0) + co.max(0)) / 2)[:2], lo + (hi - lo) * f)) * math.sin(math.pi * f)
    pts = [Vector(low), Vector(top)]
    for f, turn in ((.16, 0), (.38, .5), (.63, 0), (.85, .5)):
        c = axis(f)
        for i in range(SIDES):
            a = 2 * math.pi * (i + turn) / SIDES + .2
            h = t.ray_cast(c, Vector((math.cos(a), math.sin(a), 0)))
            pts.append(h[0] if h[0] else c)
    bm = bmesh.new()
    for p in pts:
        bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in r["geom_interior"] if isinstance(v, bmesh.types.BMVert)], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    n = bpy.data.meshes.new("gem")
    bm.to_mesh(n)
    bm.free()
    return n


def slimmer(wood):
    """Thins the shaft around its own crooked centre line, so it keeps its shape. Returns a function that moves points."""
    bm = bmesh.new()
    bm.from_mesh(wood)
    H = np.arange(.01, SLIM_TO, .01)
    mid, rad = [], []
    for z in H:
        pts = []
        for e in bm.edges:
            a, b = e.verts[0].co, e.verts[1].co
            if (a.z - z) * (b.z - z) < 0:
                pts.append(a.lerp(b, (z - a.z) / (b.z - a.z))[:2])
        p = np.array(pts)
        c = (p.min(0) + p.max(0)) / 2
        a = np.sort(np.arctan2(*(p - c).T))
        mid.append(c)
        rad.append(np.linalg.norm(p - c, axis=1).mean())
    bm.free()
    soft = np.exp(-np.arange(-4, 5) ** 2 / 8.)
    soft /= soft.sum()
    even = lambda v: np.convolve(np.pad(v, 4, mode="edge"), soft, "valid")
    X, Y, R = even(np.array(mid)[:, 0]), even(np.array(mid)[:, 1]), even(np.array(rad))
    print("SHAFT radius mm before", (R[::12] * 1000).round(0).tolist())
    mean = R.mean()

    def lift(z):
        """Makes room for the hand: what is at .98 m goes up to 1.035, the floor end and the stone stay."""
        x, y = ((0, .98), (0, 1.035)) if z < .98 else ((.98, 1.235), (1.035, 1.235))
        t = lambda q: np.interp(q, (0, .98, 1.235), (0, 1.035, 1.235))
        return float(np.mean([t(q) for q in np.linspace(z - .04, z + .04, 9)])) if .05 < z < 1.19 else float(t(z))

    def move(m):
        for v in m.vertices:
            z = v.co.z
            if z >= FULL_FROM:
                continue
            t = min(1, max(0, (z - SLIM_TO) / (FULL_FROM - SLIM_TO)))
            t = t * t * (3 - 2 * t)
            k = GRIP / mean * (mean / np.interp(z, H, R)) ** .8
            k = k + (1 - k) * t
            c = np.interp(z, H, X), np.interp(z, H, Y)
            v.co.z = lift(z)
            v.co.x, v.co.y = c[0] + (v.co.x - c[0]) * k, c[1] + (v.co.y - c[1]) * k
    return move


# ---- shape
me = src.data
zs = [v.co.z for v in me.vertices]
k = HEIGHT / (max(zs) - min(zs))
parts = split(me)
crystal = min(range(len(parts)), key=lambda i: len(parts[i]))
wood = piece(me, parts[0], k, "wood")
stone = gem(piece(me, parts[crystal], k, "stone"))
vines = piece(me, [v for i, p in enumerate(parts) if i not in (0, crystal) for v in p], k, "vines")
print("MENDED", mend(vines))
slim = slimmer(wood)
slim(wood), slim(vines)
print("BURIED vine faces dropped", drop_buried(vines, wood), "of", 8118)
room = BUDGET - tris(stone)
wood2 = cut(wood, int(room * WOOD_SHARE))
vines2 = cut(vines, room - tris(wood2))
print("TRIANGLES wood", tris(wood2), "vines", tris(vines2), "gem", tris(stone), "total", tris(wood2) + tris(vines2) + tris(stone))
for a, b, n in ((wood, wood2, "wood"), (vines, vines2, "vines")):
    t = tree(b)
    d = np.array([t.find_nearest(v.co)[3] for v in a.vertices]) * 1000
    print("MOVED", n, "mm mean %.2f max %.2f" % (d.mean(), d.max()))

bm = bmesh.new()
kind = bm.faces.layers.int.new("kind")
for i, m in enumerate((wood2, vines2, stone)):
    n0 = len(bm.faces)
    bm.from_mesh(m)
    bm.faces.ensure_lookup_table()
    for f in bm.faces[n0:]:
        f[kind], f.smooth, f.material_index = i, i < 2, i == 2
for e in bm.edges:
    if len(e.link_faces) == 2 and e.link_faces[0][kind] < 2 and e.calc_face_angle(0) > math.radians(52):
        e.smooth = False
low = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= low
new = bpy.data.meshes.new("Mage_Staff")
bm.to_mesh(new)
bm.free()
o = bpy.data.objects.new("Mage_Staff", new)
bpy.context.scene.collection.objects.link(o)
for x in bpy.data.objects:
    x.select_set(False)
    if x != o:
        x.hide_render = True
o.select_set(True)
bpy.context.view_layer.objects.active = o

# ---- colour of every gem face: brighter towards the top, every face a little different
col = new.attributes.new("gem", "FLOAT_COLOR", "CORNER")
rng = np.random.default_rng(4)
g = [p for p in new.polygons if p.material_index]
z0, z1 = min(new.vertices[v].co.z for p in g for v in p.vertices), max(new.vertices[v].co.z for p in g for v in p.vertices)
deep, light, shine = (np.array(srgb(*c)) for c in ((34, 132, 226), (104, 206, 252), (230, 249, 255)))
for p in g:
    tone = rng.uniform(-.42, .42)
    for l in p.loop_indices:
        h = (new.vertices[new.loops[l].vertex_index].co.z - z0) / (z1 - z0)
        a = min(1, max(0, .25 + .6 * h + tone))
        c = deep * (1 - a) + light * a
        b = max(0, tone - .16) * 2.8 * h
        col.data[l].color = tuple(c * (1 - b) + shine * b)

# ---- unwrap
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.004, area_weight=.2)
bpy.ops.object.mode_set(mode="OBJECT")


# ---- paint: wood grain and leafy green, baked to one picture
def paint(which, im):
    m = bpy.data.materials.new("_paint%d" % which)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes.new, t.links.new
    out, em, pic = N("ShaderNodeOutputMaterial"), N("ShaderNodeEmission"), N("ShaderNodeTexImage")
    pic.image = im
    t.nodes.active = pic
    L(em.outputs[0], out.inputs["Surface"])
    if which == 2:
        a = N("ShaderNodeAttribute")
        a.attribute_name = "gem"
        L(a.outputs["Color"], em.inputs["Color"])
        return m

    def ramp(fac, stops):
        r = N("ShaderNodeValToRGB")
        e = r.color_ramp.elements
        while len(e) < len(stops):
            e.new(.5)
        for i, (p, c) in enumerate(stops):
            e[i].position, e[i].color = p, c
        L(fac, r.inputs["Fac"])
        return r.outputs["Color"]

    def noise(scale, stretch, detail, bend=0.):
        c, mp, n = N("ShaderNodeTexCoord"), N("ShaderNodeMapping"), N("ShaderNodeTexNoise")
        mp.inputs["Scale"].default_value = stretch
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Distortion"].default_value = scale, detail, bend
        L(c.outputs["Object"], mp.inputs["Vector"])
        L(mp.outputs[0], n.inputs["Vector"])
        return next(s for s in n.outputs if s.enabled and s.type == "VALUE")

    def mix(a, b, fac, how):
        x = N("ShaderNodeMix")
        x.data_type, x.blend_type = "RGBA", how
        s = [i for i in x.inputs if i.enabled]
        s[0].default_value = fac
        L(a, s[1]), L(b, s[2])
        return next(q for q in x.outputs if q.enabled)
    grey = lambda v: (v, v, v, 1)
    if which == 0:
        c = ramp(noise(26, (1, 1, .10), 5, .6), [(.30, srgb(84, 52, 32)), (.47, srgb(124, 82, 50)), (.60, srgb(150, 104, 66)), (.74, srgb(178, 131, 88))])
        c = mix(c, ramp(noise(60, (1, 1, .06), 3, .4), [(.36, grey(.55)), (.46, grey(1))]), .75, "MULTIPLY")
        c = mix(c, ramp(noise(5, (1, 1, .5), 2), [(.35, grey(.78)), (.65, grey(1))]), .8, "MULTIPLY")
    else:
        c = ramp(noise(16, (1, 1, 1), 3, .3), [(.32, srgb(52, 104, 44)), (.50, srgb(82, 142, 58)), (.70, srgb(128, 180, 82))])
    ao = N("ShaderNodeAmbientOcclusion")
    ao.samples, ao.inputs["Distance"].default_value = 16, .035
    c = mix(c, ramp(ao.outputs["AO"], [(.15, srgb(118, 104, 112)), (.80, grey(1))]), 1, "MULTIPLY")
    L(c, em.inputs["Color"])
    return m


im = bpy.data.images.new("staff_color", TEX, TEX, alpha=False)
for i in range(3):
    new.materials.append(paint(i, im))
kinds = [d.value for d in new.attributes["kind"].data]
for p in new.polygons:
    p.material_index = kinds[p.index]
s = bpy.context.scene
try:
    s.render.engine = "CYCLES"
except TypeError as e:
    print(e)
s.cycles.device, s.cycles.samples = "CPU", 32
s.render.bake.margin = 6
bpy.ops.object.bake(type="EMIT", margin=6)
im.filepath_raw, im.file_format = HERE + "staff_color.png", "PNG"
im.save()
im.pack()

# ---- final materials
new.materials.clear()


def final(name, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    x = t.nodes.new("ShaderNodeTexImage")
    x.image, x.location = im, (b.location.x - 320, b.location.y)
    t.links.new(x.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    return m, t, b, x


new.materials.append(final("Staff_Wood_Vines", .75)[0])
m, t, b, x = final("Staff_Crystal", .10)
t.links.new(x.outputs["Color"], b.inputs["Emission Color"])          # a soft light of its own, so it stays blue in the shade
for k, v in (("Emission Strength", .28), ("Alpha", .42), ("IOR", 1.6), ("Coat Weight", 1), ("Coat Roughness", .02)):
    b.inputs[k].default_value = v
m.surface_render_method, m.use_transparency_overlap = "BLENDED", True  # see the far side of the stone and what is behind it
new.materials.append(m)
for p in new.polygons:
    p.material_index = kinds[p.index] == 2
for a in ("kind", "gem"):
    new.attributes.remove(new.attributes[a])
new.validate()
print("DONE", tris(new), "triangles", [round(x, 4) for x in o.dimensions], "materials", [m.name for m in new.materials], "uv", [u.name for u in new.uv_layers])
bpy.data.objects.remove(src)
for m in list(bpy.data.materials):
    if m.name.startswith("_paint"):
        bpy.data.materials.remove(m)
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=HERE + "staff.blend", compress=True)
