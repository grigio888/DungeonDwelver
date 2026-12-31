"""Paints the hair texture for "Mage_Hair" from its shape. Runs inside Blender.

    g = {}; exec(open(".../paint_hair.py").read(), g); g["unwrap"](o); g["paint"](o)

The image is painted in thin bands so it never needs much memory at once.
"""
import math

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

BASE, DARK, LIGHT, SHINE = "6F4A38", "3C231B", "8E6149", "BE9270"
CENTRE = np.array((0, -.02, 1.60))      # strands fan out from above this point


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unwrap(o):
    if not o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.0025, area_weight=.3)
    bpy.ops.object.mode_set(mode="OBJECT")
    o.select_set(False)


def shade_points(mesh, body, reach=.05, rays=40):
    """Per vertex: openness (1 = open, 0 = buried) and ridge (+) or crease (-)."""
    co, vn = np.array([v.co for v in mesh.vertices]), np.array([v.normal for v in mesh.vertices])
    polys = [tuple(p.vertices) for p in mesh.polygons]
    bco = [v.co.copy() for v in body.data.vertices]
    n = len(co)
    tree = BVHTree.FromPolygons([Vector(c) for c in co] + bco, polys + [tuple(i + n for i in p.vertices) for p in body.data.polygons])
    k = np.arange(rays) + .5
    ph, ct, st = k * math.pi * (1 + 5 ** .5), np.sqrt(1 - k / rays), np.sqrt(k / rays)
    ao = np.ones(n)
    for i in range(n):
        nrm = Vector(vn[i])
        if nrm.length < .5:
            continue
        a = nrm.orthogonal().normalized()
        b, p, s = nrm.cross(a), Vector(co[i]) + nrm * .0008, 0
        for q in range(rays):
            h = tree.ray_cast(p, a * (math.cos(ph[q]) * st[q]) + b * (math.sin(ph[q]) * st[q]) + nrm * ct[q], reach)
            if h[0] is not None:
                s += 1 - h[3] / reach
        ao[i] = 1 - s / rays
    cv, cnt = np.zeros(n), np.zeros(n)
    for e in mesh.edges:
        a, b = e.vertices
        d = co[b] - co[a]
        length = max(np.linalg.norm(d), 1e-6)
        cv[a] -= vn[a] @ d / length
        cv[b] += vn[b] @ d / length
        cnt[a] += 1
        cnt[b] += 1
    return co, vn, ao, cv / np.maximum(cnt, 1)


def colour(p, n, ao, cv, tables):
    n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-6)
    ao = np.clip(ao, 0, 1)
    c = np.tile(rgb(BASE), (len(p), 1))

    def mix(col, a):
        nonlocal c
        c += (rgb(col) - c) * np.clip(a, 0, 1)[:, None]

    def noise(x, name):                 # loops around the head
        v = tables[name]
        q = (x / (2 * math.pi) % 1) * len(v)
        i = q.astype(int) % len(v)
        f = q - np.floor(q)
        f = f * f * (3 - 2 * f)
        return v[i] * (1 - f) + v[(i + 1) % len(v)] * f

    d = p - CENTRE
    ang, el, z = np.arctan2(d[:, 0], -d[:, 1]), np.arctan2(d[:, 2], np.hypot(d[:, 0], d[:, 1])), p[:, 2]
    sway = ang + .05 * np.sin(z * 38 + 3 * np.sin(ang * 3))
    broad, mid, fine = noise(sway, "broad"), noise(sway, "mid"), noise(sway, "fine")
    out = step(-.15, .35, (n * d).sum(1) / np.linalg.norm(d, axis=1))
    mix(LIGHT, .50 * step(.05, .85, broad))
    mix(DARK, .36 * step(.1, .9, -broad))
    mix(DARK, .40 * step(.35, .9, mid))
    mix(LIGHT, .34 * step(.4, .95, -mid))
    mix(DARK, .16 * step(.2, 1, fine))
    mix(LIGHT, .12 * step(.2, 1, -fine))
    mix(DARK, .30 * step(1.53, 1.42, z))
    mix(LIGHT, .16 * step(1.66, 1.73, z))
    ring = np.radians(24 + 5 * noise(sway, "ring") + 3 * noise(sway, "ring_fine"))
    half = np.radians(8.5 + 4 * noise(sway, "width"))
    mix(SHINE, .52 * step(1.05, .45, abs(el - ring) / np.maximum(half, .03)) * step(-.6, .3, mid + .3 * fine) * out)
    mix(LIGHT, .45 * step(.06, .30, cv))
    mix(DARK, .75 * step(.03, .28, -cv))
    mix(DARK, .85 * (1 - ao) ** 1.15)
    mix(DARK, .55 * (1 - out))
    return np.clip(c, 0, 1)


def paint(o, size=2048, band=128):
    mesh = o.data
    co, vn, ao, cv = shade_points(mesh, bpy.data.objects["anime girl 3d model"])
    mesh.calc_loop_triangles()
    loops = np.array([t.loops for t in mesh.loop_triangles])
    verts = np.array([t.vertices for t in mesh.loop_triangles])
    uv = np.array([l.uv[:] for l in mesh.uv_layers[0].data])[loops] * size
    rng = np.random.default_rng(5)
    tables = {k: rng.uniform(-1, 1, n) for k, n in (("broad", 34), ("mid", 120), ("fine", 330), ("ring", 46), ("ring_fine", 150), ("width", 80))}
    img, on = np.zeros((size, size, 3), np.float32), np.zeros((size, size), bool)
    data = np.hstack([co, vn, ao[:, None], cv[:, None]])
    for y0 in range(0, size, band):
        y1 = min(y0 + band, size)
        buf, hit = np.zeros((y1 - y0, size, 8), np.float32), np.zeros((y1 - y0, size), bool)
        for t in np.nonzero((uv[:, :, 1].min(1) < y1) & (uv[:, :, 1].max(1) >= y0))[0]:
            a, b, c = uv[t]
            lo = np.maximum(np.floor(uv[t].min(0)).astype(int), (0, y0))
            hi = np.minimum(np.ceil(uv[t].max(0)).astype(int), (size - 1, y1 - 1))
            det = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
            if abs(det) < 1e-9 or (hi < lo).any():
                continue
            x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
            l1 = ((b[1] - c[1]) * (x + .5 - c[0]) + (c[0] - b[0]) * (y + .5 - c[1])) / det
            l2 = ((c[1] - a[1]) * (x + .5 - c[0]) + (a[0] - c[0]) * (y + .5 - c[1])) / det
            l3 = 1 - l1 - l2
            w = (l1 >= -1e-4) & (l2 >= -1e-4) & (l3 >= -1e-4)
            if w.any():
                buf[y[w] - y0, x[w]] = np.stack([l1[w], l2[w], l3[w]], 1) @ data[verts[t]]
                hit[y[w] - y0, x[w]] = True
        if hit.any():
            q = buf[hit].astype(float)
            img[y0:y1][hit] = colour(q[:, :3], q[:, 3:6], q[:, 6], q[:, 7], tables)
            on[y0:y1] = hit
    filled = on.mean()
    for _ in range(8):                  # bleed colour past the seams
        s, n = np.zeros_like(img), np.zeros((size, size), np.float32)
        for shift in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k = np.roll(on, shift, (0, 1))
            s += np.roll(img, shift, (0, 1)) * k[..., None]
            n += k
        edge = ~on & (n > 0)
        img[edge] = s[edge] / n[edge][:, None]
        on |= edge
    img[~on] = rgb(BASE)

    im = bpy.data.images.get("hair_base_color")
    if im and im.size[0] != size:
        im.scale(size, size)
    im = im or bpy.data.images.new("hair_base_color", size, size, alpha=False)
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = img
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()

    mat = bpy.data.materials.get("Mage_Hair") or bpy.data.materials.new("Mage_Hair")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    b = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    tx = next((n for n in nodes if n.type == "TEX_IMAGE"), None) or nodes.new("ShaderNodeTexImage")
    tx.image, tx.location = im, (-400, 200)
    if not b.inputs["Base Color"].is_linked:
        mat.node_tree.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .55
    next(i for i in b.inputs if i.identifier in ("Specular IOR Level", "Specular")).default_value = .25
    mesh.materials.clear()
    mesh.materials.append(mat)
    return dict(filled=round(float(filled), 2), crease=np.percentile(cv, [2, 10, 50, 90, 98]).round(2).tolist())
