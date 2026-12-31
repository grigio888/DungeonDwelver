"""Step 2: the light mesh. Background Blender on art-source/mage/mage.blend (not changed).

    blender -b --factory-startup mage.blend --python build_low.py -- work_folder

Keeps the faces record.py saw, reduces each part to its BUDGET, unwraps all parts onto one page and bakes the original
colours and folds onto it. Writes work/low.blend (one object per part, in the rest pose) and mage_albedo.png,
mage_normal.png, mage_orm.png in this folder. The staff is step 4.
"""
import glob
import math
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

W = sys.argv[sys.argv.index("--") + 1]
HERE = "/var/home/ps5/Desktop/testing/art-source/mage_game/"
PARTS = dict(body="anime girl 3d model", robe="white robe 3d model", hair="Mage_Hair", hat="Mage_Hat", boots="Mage_Boots", face="Mage_Face")
BUDGET = dict(body=2100, robe=4350, hair=2400, hat=1350, boots=640, face=400)       # triangles; boots: one of them
SHARP = dict(body=1.7, robe=1., hair=1.15, hat=1., boots=1.5)                      # how much of the page a part gets for its size
ROUGH = dict(body=.62, robe=.86, hair=.55, hat=.88, boots=.6)
PAGE = 2048
sc = bpy.context.scene
rig = bpy.data.objects["Mage_Rig"]
rec = [np.load(f) for f in sorted(glob.glob(W + "/rec_*.npz"))]


def tris(m):
    m.calc_loop_triangles()
    return len(m.loop_triangles)


def link(name, m):
    o = bpy.data.objects.new(name, m)
    sc.collection.objects.link(o)
    return o


def part(k, faces, name):
    """A copy of a part with only these faces, in the rest pose."""
    o = bpy.data.objects[PARTS[k]]
    m = o.data.copy()
    if m.shape_keys:
        c = np.array([p.co for p in m.shape_keys.key_blocks["Under_Hat"].data])
        t = bpy.data.objects.new("_t", m)
        t.shape_key_clear()
        m.vertices.foreach_set("co", c.astype(np.float32).ravel())
        bpy.data.objects.remove(t)
    bm = bmesh.new()
    bm.from_mesh(m)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not faces[f.index]], context="FACES")
    if k == "boots" and name.startswith("cut"):
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.x < 0], context="VERTS")
    bm.to_mesh(m)
    bm.free()
    m.update()
    return link(name, m)


def patch(on, pol, most):
    """Gives back small islands of missing faces, so nothing has a hole."""
    side = {}
    for i, q in enumerate(pol):
        for a, b in zip(q, q[1:] + q[:1]):
            side.setdefault((min(a, b), max(a, b)), []).append(i)
    near = {}
    for f in side.values():
        for i in f:
            near.setdefault(i, set()).update(j for j in f if j != i)
    on, left, n = on.copy(), {i for i in range(len(pol)) if not on[i]}, 0
    while left:
        st = [left.pop()]
        c = [st[0]]
        while st:
            for j in near.get(st.pop(), ()):
                if j in left:
                    left.remove(j), st.append(j), c.append(j)
        edge = {j for i in c for j in near.get(i, ()) if on[j]}
        if len(c) <= most and edge:
            on[c], n = True, n + len(c)
    return on, n


def close(m, most=14):
    """Fills the gaps the missing lining leaves in the outer cloth. The belt (its own layers) and big openings stay."""
    bm = bmesh.new()
    bm.from_mesh(m)
    mark = bm.faces.layers.int.new("filled")
    left, scraps = set(bm.faces), []                   # loose bits of the lining; the belt and its buckle are loose too, but wanted
    while left:
        st, c = [left.pop()], []
        while st:
            c.append(st.pop())
            for e in c[-1].edges:
                for f in e.link_faces:
                    if f in left:
                        left.remove(f), st.append(f)
        at = sum((f.calc_center_median() for f in c), Vector()) / len(c)
        if len(c) < 25 and not (at.y < -.1 and 1 < at.z < 1.1):
            scraps += c
    print("SCRAPS", len(scraps), "triangles removed")
    bmesh.ops.delete(bm, geom=scraps, context="FACES")
    follow, new = {}, []
    for f in bm.faces:
        for l in f.loops:
            if l.link_loop_radial_next is l:           # an open edge: the next one is found by turning around its end
                k = l.link_loop_next
                while k.link_loop_radial_next is not k:
                    k = k.link_loop_radial_next.link_loop_next
                follow[l] = k
    while follow:
        first, k = next(iter(follow.items()))
        ring = [first]
        del follow[first]
        while k is not first and k in follow:
            ring.append(k)
            k = follow.pop(k)
        vs = [l.vert for l in ring][::-1]
        if k is first and 2 < len(vs) <= most and len(set(vs)) == len(vs) and not any(1.005 < v.co.z < 1.1 for v in vs) and bm.faces.get(vs) is None:
            new.append(vs)
    new = [bm.faces.new(vs) for vs in new]
    for f in new:
        f.smooth = True
    print("CLOSED", len(new), "gaps")
    for f in bmesh.ops.triangulate(bm, faces=new)["faces"]:
        f[mark] = 1
    bm.to_mesh(m)
    bm.free()


high, low = {}, {}
for k in PARTS:
    seen = np.any([r["seen_" + k] for r in rec], 0)
    if k == "boots":                                  # both boots are the same one, mirrored
        n = len(seen) // 2
        seen = np.concatenate([seen[:n] | seen[n:]] * 2)
    allv = [tuple(p.vertices) for p in bpy.data.objects[PARTS[k]].data.polygons]
    whole, n1 = patch(rec[0]["keep_" + k], allv, 25 if k == "robe" else 0)
    seen, n2 = patch(seen, allv, 25)
    seen &= whole
    print("HOLES", k, "closed", n1, n2)
    high[k] = part(k, whole, "high_" + k)
    o = part(k, seen, "cut_" + k)
    m = o.data
    before = tris(m)
    if k != "face":
        while m.uv_layers:
            m.uv_layers.remove(m.uv_layers[0])
        if "custom_normal" in m.attributes:
            m.attributes.remove(m.attributes["custom_normal"])
        bm = bmesh.new()                              # points doubled along old texture seams would tear
        bm.from_mesh(m)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
        bm.to_mesh(m)
        bm.free()
    d = o.modifiers.new("d", "DECIMATE")
    d.use_collapse_triangulate, d.ratio = True, min(BUDGET[k] / before, 1)
    for _ in range(12):
        bpy.context.view_layer.update()
        n = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        if tris(n) <= BUDGET[k]:
            break
        d.ratio *= .995 * BUDGET[k] / tris(n)
    bpy.data.objects.remove(o)
    low[k] = link("low_" + k, n)
    n.name = "low_" + k
    if k == "robe":
        close(n)
    n.vertices.foreach_get("co", x := np.empty(len(n.vertices) * 3, np.float32))
    for p in n.polygons:
        p.use_smooth = True
    if k != "face":
        n.materials.clear()
    print("LOW", k, before, "->", tris(n), "triangles", len(n.vertices), "points")
for o in bpy.data.objects:
    o.select_set(False)
b = low["body"].data                                  # the sprites sit 1.5 mm in front of the lighter head
skin = BVHTree.FromPolygons([v.co.copy() for v in b.vertices], [tuple(p.vertices) for p in b.polygons])
for v in low["face"].data.vertices:
    q, n, _, d = skin.find_nearest(v.co)
    v.co += n * max(.0015 - (v.co - q).dot(n), 0)

# ---- one page for everything but the sprites
work = [k for k in low if k != "face"]
for k in work:
    o = low[k]
    if k == "boots":
        bm = bmesh.new()
        bm.from_mesh(o.data)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(50):
                e.smooth = False
        bm.to_mesh(o.data)
        bm.free()
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(dict(hair=82, robe=66, hat=66).get(k, 62)), island_margin=0, area_weight=.2, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    u = np.empty(len(o.data.loops) * 2, np.float32)
    o.data.uv_layers.active.data.foreach_get("uv", u)
    u = u.reshape(-1, 2)
    o.data.calc_loop_triangles()
    L = np.array([t.loops[:] for t in o.data.loop_triangles])
    a, b = u[L[:, 1]] - u[L[:, 0]], u[L[:, 2]] - u[L[:, 0]]
    if k == "body":                                   # arms and legs are hardly ever seen: less room for them
        up = list(range(len(u)))

        def top(x):
            while up[x] != x:
                up[x] = up[up[x]]
                x = up[x]
            return x
        first = {}
        for t in o.data.polygons:
            for l in t.loop_indices:
                up[top(l)] = top(t.loop_indices[0])
                q = (o.data.loops[l].vertex_index, round(float(u[l, 0]), 5), round(float(u[l, 1]), 5))
                up[top(l)] = top(first.setdefault(q, l))
        isle = np.array([top(i) for i in range(len(u))])
        co = np.array([o.data.vertices[l.vertex_index].co for l in o.data.loops])
        for i in np.unique(isle):
            c = co[isle == i].mean(0)
            if .15 < abs(c[0]) < .55 or c[2] < 1.2:
                u[isle == i] *= .45
    flat, real = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2, sum(t.area for t in o.data.loop_triangles)
    u *= SHARP[k] * math.sqrt(real / flat)
    o.data.uv_layers.active.data.foreach_set("uv", u.ravel())
    o.data.uv_layers.active.name = "UVMap"
    o.select_set(False)
for k in work:
    low[k].select_set(True)
bpy.context.view_layer.objects.active = low["robe"]
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.select_all(action="SELECT")
bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=.0022, shape_method="CONCAVE")
bpy.ops.object.mode_set(mode="OBJECT")
used = 0
for k in work:
    m = low[k].data
    m.calc_loop_triangles()
    u = np.array([d.uv for d in m.uv_layers.active.data])
    L = np.array([t.loops[:] for t in m.loop_triangles])
    a, b = u[L[:, 1]] - u[L[:, 0]], u[L[:, 2]] - u[L[:, 0]]
    q = np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2
    used += q
    print("PAGE", k, "%.0f%%" % (q * 100), "pixels per cm %.1f" % (PAGE * math.sqrt(q / sum(t.area for t in m.loop_triangles)) / 100))
print("PAGE used %.0f%%" % (used * 100))

# ---- bake
try:
    sc.render.engine = "CYCLES"
except TypeError as e:
    print(e)
sc.cycles.device, sc.cycles.samples = "CPU", 16
sc.view_settings.view_transform = "Standard"
fin = bpy.data.materials.new("Mage")
fin.use_nodes = True
node = fin.node_tree.nodes.new("ShaderNodeTexImage")
fin.node_tree.nodes.active = node
for k in work:
    low[k].data.materials.append(fin)
    for p in low[k].data.polygons:
        p.material_index = 0
for o in bpy.data.objects:
    o.hide_render = True


def flat(m, value=None):
    """Material that shines with its own colour (or one value), for a clean copy of the picture."""
    m = m.copy()
    T = m.node_tree
    p, out = (next(n for n in T.nodes if n.type == t) for t in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"))
    e = T.nodes.new("ShaderNodeEmission")
    c = p.inputs["Base Color"]
    if value is not None:
        e.inputs["Color"].default_value = value
    elif c.is_linked:
        T.links.new(c.links[0].from_socket, e.inputs["Color"])
    else:
        e.inputs["Color"].default_value = c.default_value
    T.links.new(e.outputs[0], out.inputs["Surface"])
    return m


REACH = dict(body=(.004, .012), robe=(.012, .030), hair=(.008, .020), hat=(.007, .018), boots=(.003, .008))


def bake(name, kind, mats, linear=False, base=(0, 0, 0, 1), samples=16, size=PAGE):
    im = bpy.data.images.new(name, size, size, alpha=False)
    if linear:
        im.colorspace_settings.name = "Non-Color"
    im.generated_color = base
    node.image, sc.cycles.samples = im, samples
    for k in work:
        h, l = high[k], low[k]
        old = list(h.data.materials)
        if mats:
            for i, m in enumerate(old):
                h.data.materials[i] = mats(k, m)
        for o in bpy.data.objects:
            o.select_set(o in (h, l))
            o.hide_render = o not in (h, l)
        bpy.context.view_layer.objects.active = l
        bpy.ops.object.bake(type=kind, use_selected_to_active=True, cage_extrusion=REACH[k][0], max_ray_distance=REACH[k][1], margin=0, use_clear=False, normal_space="TANGENT")
        for i, m in enumerate(old):
            h.data.materials[i] = m
    return im


if not high["hair"].data.materials:
    raise SystemExit("hair has no material")
col = bake("mage_albedo", "EMIT", lambda k, m: flat(m), base=(.5, .5, .5, 1))
nor = bake("mage_normal", "NORMAL", None, linear=True, base=(.5, .5, 1, 1))
ao = bake("_ao", "AO", None, linear=True, base=(1, 1, 1, 1), samples=48, size=PAGE // 2)
rough = bake("_rough", "EMIT", lambda k, m: flat(m, (ROUGH[k],) * 3 + (1,)), linear=True, samples=1)


def pixels(i):
    x = np.empty(len(i.pixels), np.float32)
    i.pixels.foreach_get(x)
    return x.reshape(i.size[1], i.size[0], 4)


def spread(x, full, rounds=12):
    """Fills the empty room around the pieces (and spots no ray reached) from their edges."""
    x, full = x.copy(), full.copy()
    for _ in range(rounds):
        t, n = np.zeros_like(x), np.zeros(full.shape, np.float32)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            f = np.roll(full, (dy, dx), (0, 1))
            t += np.roll(x, (dy, dx), (0, 1)) * f[..., None]
            n += f
        new = ~full & (n > 0)
        x[new] = t[new] / n[new][:, None]
        full |= new
    return x


def half(x):
    return (x[::2, ::2] + x[1::2, ::2] + x[::2, 1::2] + x[1::2, 1::2]) / 4


def drawn(o, which, size):
    """The pixels that some triangles of a part cover on the page."""
    m, on = o.data, np.zeros((size, size), bool)
    m.calc_loop_triangles()
    for t in m.loop_triangles:
        if which[t.polygon_index]:
            p = np.array([m.uv_layers["UVMap"].data[l].uv for l in t.loops]) * size
            a, b = np.maximum(np.floor(p.min(0)).astype(int) - 1, 0), np.minimum(np.ceil(p.max(0)).astype(int) + 2, size)
            y, x = np.mgrid[a[1]:b[1], a[0]:b[0]] + .5
            e = [(p[(i + 1) % 3][0] - p[i][0]) * (y - p[i][1]) - (p[(i + 1) % 3][1] - p[i][1]) * (x - p[i][0]) for i in range(3)]
            on[a[1]:b[1], a[0]:b[0]] |= (np.min(e, 0) > -.5) | (np.max(e, 0) < .5)
    return on


r = pixels(rough)
full = r[..., 1] > .01
m = low["robe"].data                                   # nothing to copy in the filled gaps: they get the colour of the cloth around them
fill, side = np.array([d.value for d in m.attributes["filled"].data], bool), {}
for q in m.polygons:
    for e in q.edge_keys:
        side.setdefault(e, []).append(q.index)
C, N, O = pixels(col), pixels(nor), pixels(ao)
full_o = full[::2, ::2] & full[1::2, 1::2]
left = set(np.nonzero(fill)[0])
while left:
    gap, st, by = [], [left.pop()], set()
    while st:
        gap.append(st.pop())
        for e in m.polygons[gap[-1]].edge_keys:
            for q in side[e]:
                if q in left:
                    left.remove(q), st.append(q)
                elif not fill[q]:
                    by.add(q)
    at = [np.mean([m.uv_layers["UVMap"].data[l].uv for l in m.polygons[q].loop_indices], 0) for q in by]
    which = np.isin(np.arange(len(fill)), gap)
    big, small = drawn(low["robe"], which, PAGE), drawn(low["robe"], which, PAGE // 2)
    C[big] = np.median([C[tuple((u[::-1] * PAGE).astype(int))] for u in at], 0)
    O[small] = np.median([O[tuple((u[::-1] * PAGE // 2).astype(int))] for u in at], 0)
    N[big], r[big] = (.5, .5, 1, 1), (ROUGH["robe"],) * 3 + (1,)
    full |= big
    full_o |= small
for i, x in (col, C), (nor, N):
    i.pixels.foreach_set(spread(x, full).ravel())
r, a = half(spread(r, full)), spread(O, full_o)
a[..., 0], a[..., 1], a[..., 2], a[..., 3] = np.clip(.5 + .52 * a[..., 0], 0, 1), r[..., 1], 0, 1             # soft: cape and sleeves move
orm = bpy.data.images.new("mage_orm", PAGE // 2, PAGE // 2, alpha=False)
orm.colorspace_settings.name = "Non-Color"
orm.pixels.foreach_set(a.ravel())
for i in (col, nor, orm):
    i.filepath_raw, i.file_format = HERE + i.name + ".png", "PNG"
    i.save()
    i.pack()

# ---- the legs under the skirt a little thinner, so that knees stay inside the lighter cloth
from mathutils.geometry import intersect_point_line
B = rig.data.bones
for v in low["body"].data.vertices:
    if .1 < v.co.z < 1. and abs(v.co.x) < .3:
        s, best = "L" if v.co.x > 0 else "R", None
        for n in ("DEF-thigh.", "DEF-shin."):
            q, t = intersect_point_line(v.co, B[n + s].head_local, B[n + s].tail_local)
            q = B[n + s].head_local.lerp(B[n + s].tail_local, min(max(t, 0), 1))
            best = q if best is None or (v.co - q).length < (v.co - best).length else best
        soft = min(max((v.co.z - .1) / .12, 0), max((1. - v.co.z) / .2, 0), 1)
        v.co = best.lerp(v.co, 1 - (.25 + .15 * min(max((v.co.z - .3) / .1, 0), 1)) * soft)
h, t = B["DEF-shin.L"].head_local, B["DEF-shin.L"].tail_local
for v in low["boots"].data.vertices:                  # the same for the top of the boots
    q, n = intersect_point_line(v.co, h, t)
    v.co = q.lerp(v.co, 1 - .14 * min(max((v.co.z - .06) / .05, 0), 1))

# ---- second boot, clean file
bm = bmesh.new()
bm.from_mesh(low["boots"].data)
n = len(bm.faces)
bm.from_mesh(low["boots"].data)
bm.faces.ensure_lookup_table()
for v in {v for f in bm.faces[n:] for v in f.verts}:
    v.co.x *= -1
bmesh.ops.reverse_faces(bm, faces=bm.faces[n:])
bm.to_mesh(low["boots"].data)
bm.free()
print("TOTAL", sum(tris(o.data) for o in low.values()), "triangles", sum(len(o.data.vertices) for o in low.values()), "points")
for o in [o for o in bpy.data.objects if o not in low.values()]:
    bpy.data.objects.remove(o)
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=W + "/low.blend", compress=True)
