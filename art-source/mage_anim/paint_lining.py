"""Paints the robe's lining like the cloth beside it wherever it can turn outwards. Runs inside Blender.

    g = {}; exec(open(".../paint_lining.py").read(), g); g["paint"]()

The original picture stays in the file; the robe gets a copy called "<name>_lining".
"""
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

HERE = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"


def raster(uv, w, h):
    """Pixels inside a triangle (a little bigger, so no seams show) and their weights."""
    p = uv * (w, h) - .5
    x0, y0 = np.floor(p.min(0) - 2).astype(int)
    x1, y1 = np.ceil(p.max(0) + 2).astype(int)
    X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
    a, b, c = p
    d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
    if abs(d) < 1e-9:
        return None
    u = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / d
    v = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / d
    t = 1 - u - v
    size = np.sqrt(abs(d))
    return X % w, Y % h, np.stack([u, v, t], -1), np.minimum(np.minimum(u, v), t) * size


def colour_node(o):
    bsdf = next(n for n in o.data.materials[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    node = bsdf.inputs["Base Color"].links[0].from_node
    while node.type != "TEX_IMAGE":
        node = next(i for i in node.inputs if i.is_linked).links[0].from_node
    return node


def use(path):
    """Puts a picture made by paint(save=path) on the robe."""
    node = colour_node(bpy.data.objects["white robe 3d model"])
    old = node.image
    if old.name.endswith("_lining"):
        return old.name
    im = bpy.data.images.load(path)
    im.name, im.colorspace_settings.name = old.name + "_lining", old.colorspace_settings.name
    im.pack()
    old.use_fake_user = True
    node.image = im
    return im.name


def paint(low=0., full=.01, save=None):
    q = {}
    exec(open(HERE + "hide_lining.py").read(), q)
    o, rig = bpy.data.objects[q["ROBE"]], bpy.data.objects["Mage_Rig"]
    me = o.data
    co, polys, inner = q["lining"](o, rig)
    part = {g.index: g.name for g in o.vertex_groups if g.name.startswith("part_")}
    kind = [next((part[k.group] for k in me.vertices[p[0]].groups if k.group in part and k.weight > .5), "") for p in polys]
    node = colour_node(o)
    src = node.image
    if src.name.endswith("_lining"):
        src = bpy.data.images[src.name[:-7]]
    w, h = src.size
    px = np.empty(w * h * 4, np.float32)
    src.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2).astype(float)
    me.calc_loop_triangles()
    tri = [(t.polygon_index, list(t.loops), [Vector(co[i]) for i in t.vertices]) for t in me.loop_triangles]
    out = [t for t in tri if not inner[t[0]] and kind[t[0]] == "part_cape"]
    tree = BVHTree.FromPolygons([v for t in out for v in t[2]], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(len(out))])
    keep = np.zeros((h, w), bool)                        # never touch what the outside uses
    for t in tri:
        if not inner[t[0]]:
            r = raster(uv[t[1]], w, h)
            if r:
                k = r[3] > -.6
                keep[r[1][k], r[0][k]] = True
    new, n = px.copy(), 0
    for t in tri:
        if not inner[t[0]] or kind[t[0]] != "part_cape" or max(v.z for v in t[2]) < low:
            continue
        r = raster(uv[t[1]], w, h)
        if not r:
            continue
        k = (r[3] > -2.) & ~keep[r[1], r[0]]
        for x, y, b in zip(r[0][k], r[1][k], r[2][k]):
            p = t[2][0] * b[0] + t[2][1] * b[1] + t[2][2] * b[2]
            f = min(1, max(0, (p.z - low) / (full - low)))
            at, _, i, _ = tree.find_nearest(p)
            if f <= 0 or at is None:
                continue
            a = out[i]
            z = barycentric_transform(at, *a[2], *[Vector((*uv[l], 0)) for l in a[1]])
            c = px[int(z.y * h) % h, int(z.x * w) % w, :3]
            new[y, x, :3] = px[y, x, :3] * (1 - f) + c * f
            n += 1
    name = src.name + "_lining"
    im = bpy.data.images.get(name) or bpy.data.images.new(name, w, h, alpha=False)
    im.colorspace_settings.name = src.colorspace_settings.name
    im.pixels.foreach_set(new.ravel())
    im.update()
    if save:
        im.filepath_raw, im.file_format = save, "PNG"
        im.save()
    im.pack()
    src.use_fake_user = True
    node.image = im
    return dict(image=name, size=(w, h), pixels=n)
