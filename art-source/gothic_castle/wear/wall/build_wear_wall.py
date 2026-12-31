"""Worn variants of cs_wall_2p3 (KIT.md contract, shared wear spec, stronger chips).

    blender -b --factory-startup --python build_wear_wall.py

Writes assets/models/castle_kit/worn/<variant>.glb, plus <variant>_ao.png and <variant>_worn.blend here.
The variants differ only away from the cell seams, so they tile in any order.
Does not edit any existing kit file (the albedo PNG is only read).
"""

import math
import os
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/wear/wall")
ALBEDO = os.path.join(ROOT, "art-source/gothic_castle/textures/castle_masonry_albedo.png")
OUT_DIR = os.path.join(ROOT, "assets/models/castle_kit/worn")
# variant -> (geometry seed, cracks as (face side, target height))
VARIANTS = {
    "cs_wall_2p3": (1207, ((1, 1.8), (-1, 2.9))),
    "cs_wall_2p3_v2": (1208, ((1, 3.4), (-1, 1.3))),
    "cs_wall_2p3_v3": (1209, ()),
}

# kit dimensions (tools/build_castle_kit.py)
G, T, HW, TILE = 2.3, 0.55, 5.2, 2.3
MORT_Y, BLOCK_D, COURSE, JH, BW = 0.47, 0.08, 5.2 / 10, 0.015, 0.03

# shared wear spec
SEED = 1207
CHIP_FRACTION = 0.35              # SEED above is shared by all variants (damp noise, AO sampling)
CHIP_MIN, CHIP_MAX = 0.02, 0.03   # depth normal to the chamfer
CHIP_HALF = (0.07, 0.15)          # half length along the edge
UNEVEN = 0.01                     # faces only recess, so the bbox cannot grow
CRACK_W, CRACK_DEPTH = 0.016, 0.014
DAMP_H = 1.6                      # B: 1 at the floor, 0 from 1.6 m, power 1.3 (matches the pillar sample)
AO_DIST, AO_SIZE, AO_SAMPLES = 0.4, 1024, 128

rng = random.Random(SEED)


def damp(co):
    """B mask, same curve and noise as wear/pillar. The noise is wrapped round a cylinder along x so it tiles."""
    b = min(max(1.0 - co.z / DAMP_H, 0.0), 1.0) ** 1.3
    a, r = 2 * math.pi * co.x / G, G / (2 * math.pi)
    p = Vector((r * math.cos(a), r * math.sin(a), co.z + 1.7 * co.y))
    n = noise.noise(p * 3.1 + Vector((SEED * 0.013 + 19.0,) * 3))
    return min(max(b * (1.0 + 0.6 * n), 0.0), 1.0)


def blocks():
    out = []
    for k in range(10):
        z0 = k * COURSE + (JH if k > 0 else 0.0)
        z1 = (k + 1) * COURSE - (JH if k < 9 else 0.0)
        if k % 2 == 0:
            segs = [(JH, G / 2 - JH), (G / 2 + JH, G - JH)]
        else:
            segs = [(0.0, G / 4 - JH), (G / 4 + JH, 3 * G / 4 - JH), (3 * G / 4 + JH, G)]
        out += [(a, b, z0, z1) for a, b in segs]
    return out


def chamfered(rect):
    """Edges in CCW order bottom, right, top, left. Cell-boundary edges are never touched.

    The top edge at z = HW is bevelled because the shipped original is (float32 misses its exclusion there);
    it is matched, never chipped."""
    x0, x1, z0, z1 = rect
    return [z0 > 1e-6, x1 < G - 1e-6, True, x0 > 1e-6]


class Block:
    """One ashlar block on face side +1 (y = T) or -1 (y = 0). d = depth into the wall from the face."""

    def __init__(self, rect, side):
        self.rect, self.side = rect, side
        self.cham = chamfered(rect)
        self.chips = {}      # edge -> (t, half_len, depth)
        self.crack = None    # list of (x, z) nodes from bottom to top

    def build(self, main, col_layer, hid_layer):
        x0, x1, z0, z1 = self.rect
        cham, side = self.cham, self.side
        bm = bmesh.new()
        col = bm.loops.layers.float_color.new("Col")
        hid = bm.faces.layers.int.new("hidden")

        def v(x, z, d):
            return bm.verts.new((x, T - d if side > 0 else d, z))

        def face(verts, colors, hidden=0):
            f = bm.faces.new(verts)
            f[hid] = hidden
            for loop, (r, g) in zip(f.loops, colors):
                loop[col] = (r, g, damp(loop.vert.co), 1.0)
            return f

        corners = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        inward = [(0, 1), (-1, 0), (0, -1), (1, 0)]   # per edge, in (x, z)
        cs = []
        for i, (x, z) in enumerate(corners):
            e_prev, e_next = (i - 1) % 4, i
            fx, fz = x, z
            for e in (e_prev, e_next):
                if cham[e]:
                    fx += inward[e][0] * BW
                    fz += inward[e][1] * BW
            any_cham = cham[e_prev] or cham[e_next]
            on_boundary = not (cham[e_prev] and cham[e_next]) or z > HW - 1e-6
            d = 0.0 if on_boundary else rng.uniform(0.0, UNEVEN)
            f = v(fx, fz, d)
            r = v(x, z, BW) if any_cham else f
            mid = None
            if cham[e_prev] != cham[e_next]:
                # chamfer meets a cell boundary: keep the 2-segment bevel profile of the original there
                e = e_prev if cham[e_prev] else e_next
                c45 = 1.0 - math.cos(math.pi / 4)
                mid = v(x + inward[e][0] * BW * c45, z + inward[e][1] * BW * c45, BW * c45)
            cs.append(dict(f=f, r=r, m=mid, b=v(x, z, BLOCK_D), d=d))

        front = []        # front loop: (vert, tag)
        backs = []
        for e in range(4):
            a, b = cs[e], cs[(e + 1) % 4]
            backs.append(a["b"])
            front.append((a["f"], None))
            if not cham[e]:
                poly = [a["f"]] + [p for p in (a["m"], a["r"]) if p not in (None, a["f"])]
                poly += [a["b"], b["b"]]
                poly += [p for p in (b["r"], b["m"]) if p not in (None, b["f"])] + [b["f"]]
                face(poly, [(0.0, 0.0)] * len(poly), hidden=1)
                continue

            (ax, az), (bx, bz) = corners[e], corners[(e + 1) % 4]
            length = math.hypot(bx - ax, bz - az)
            tx, tz = (bx - ax) / length, (bz - az) / length
            nx, nz = inward[e]
            sts = []   # intermediate stations: (s along edge, inward shift of F, extra depth, wear, grime, tag)
            if e in self.chips:
                t, half, depth = self.chips[e]
                s = t * length
                push = depth * math.sqrt(2)
                skew = rng.uniform(-0.5, 0.5) * half
                sts = [(s - half, 0.0, 0.0, 1.0, 0.2, None),
                       (s + skew, push, push, 1.0, 0.45, None),
                       (s + half, 0.0, 0.0, 1.0, 0.2, None)]
            elif self.crack and e in (0, 2):
                cx = self.crack[0][0] if e == 0 else self.crack[-1][0]
                s = abs(cx - ax)
                order = ["l", "c", "r"] if e == 0 else ["r", "c", "l"]
                for tag, off in zip(order, (-CRACK_W / 2, 0.0, CRACK_W / 2)):
                    deep = CRACK_DEPTH if tag == "c" else 0.0
                    sts.append((s + off, deep, deep, 0.5, 1.0 if tag == "c" else 0.35, tag))

            strip = [(a["f"], a["r"], 0.5, 0.15)]
            for s, push, extra, wear, grime, tag in sts:
                px, pz = ax + tx * s, az + tz * s
                k = s / length
                df = a["d"] + (b["d"] - a["d"]) * k
                f = v(px + nx * (BW + push), pz + nz * (BW + push), df + (extra if tag else 0.0))
                r = v(px, pz, BW + extra)
                strip.append((f, r, wear, grime))
                front.append((f, tag))
            strip.append((b["f"], b["r"], 0.5, 0.15))

            chip = e in self.chips
            for i in range(len(strip) - 1):
                (fa, ra, wa, ga), (fb, rb, wb, gb) = strip[i], strip[i + 1]
                verts, colors = [fa, ra], [(wa, ga), (wa, ga)]
                if i == 0 and a["m"] is not None:
                    verts.insert(1, a["m"])
                    colors.insert(1, (wa, ga))
                verts += [rb]
                colors += [(wb, gb)]
                if i == len(strip) - 2 and b["m"] is not None:
                    verts.append(b["m"])
                    colors.append((wb, gb))
                verts.append(fb)
                colors.append((wb, gb))
                if chip and 0 < i < len(strip) - 2:
                    colors = [(1.0, g) for _, g in colors]
                face(verts, colors)
            side_poly = [s[1] for s in strip] + [b["b"], a["b"]]
            face(side_poly, [(0.0, 0.7)] * len(side_poly))

        face(backs[::-1], [(0.0, 1.0)] * 4, hidden=1)

        # front face, split along the crack if there is one
        if not self.crack:
            face([p for p, _ in front], [(0.0, 0.0)] * len(front))
        else:
            tags = [t for _, t in front]
            vs = [p for p, _ in front]
            n = len(vs)
            br = next(i for i in range(n) if tags[i] == "r")          # bottom edge comes first
            tr = next(i for i in range(br + 1, n) if tags[i] == "r")
            tl = next(i for i in range(tr, n) if tags[i] == "l")
            bl = next(i for i in range(n) if tags[i] == "l")
            rows = [(vs[bl], vs[bl + 1], vs[br])]
            for x, z in self.crack[1:-1]:
                d = rng.uniform(0.0, UNEVEN * 0.5)
                rows.append((v(x - CRACK_W / 2, z, d), v(x, z, d + CRACK_DEPTH), v(x + CRACK_W / 2, z, d)))
            rows.append((vs[tl], vs[tr + 1], vs[tr]))
            for (la, ca, ra), (lb, cb, rb) in zip(rows, rows[1:]):
                face([la, ca, cb, lb], [(0.4, 0.35), (0.0, 1.0), (0.0, 1.0), (0.4, 0.35)])
                face([ca, ra, rb, cb], [(0.0, 1.0), (0.4, 0.35), (0.4, 0.35), (0.0, 1.0)])
            right = vs[br:tr + 1] + [row[2] for row in rows[-2:0:-1]]
            left = vs[tl:] + vs[:bl + 1] + [row[0] for row in rows[1:-1]]
            face(right, [(0.0, 0.0)] * len(right))
            face(left, [(0.0, 0.0)] * len(left))

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")
        bad = [e for e in bm.edges if len(e.link_faces) != 2]
        if bad:
            raise RuntimeError(f"block {self.rect} side {side}: {len(bad)} non-manifold edges")
        merge(bm, main, col, hid, col_layer, hid_layer)


def merge(tmp, main, col, hid, mcol, mhid):
    # recalc_face_normals can turn a chipped block inside out: every closed solid must have positive volume
    if tmp.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(tmp, faces=list(tmp.faces))
    vmap = {v: main.verts.new(v.co) for v in tmp.verts}
    for f in tmp.faces:
        nf = main.faces.new([vmap[v] for v in f.verts])
        nf[mhid] = f[hid]
        for src, dst in zip(f.loops, nf.loops):
            dst[mcol] = src[col]
    tmp.free()


def mortar_bed(main, mcol, mhid):
    """Recessed bed, same box as the original, with edge loops up to DAMP_H so B follows its curve."""
    bm = bmesh.new()
    col = bm.loops.layers.float_color.new("Col")
    hid = bm.faces.layers.int.new("hidden")
    ring = [(0.0, BLOCK_D), (G, BLOCK_D), (G, MORT_Y), (0.0, MORT_Y)]
    levels = [[bm.verts.new((x, y, z)) for x, y in ring] for z in (0.0, COURSE, 2 * COURSE, DAMP_H, HW)]
    faces = [(levels[0][::-1], 1), (levels[-1], 0)]
    for lo, hi in zip(levels, levels[1:]):
        for i in range(4):
            j = (i + 1) % 4
            faces.append(([lo[i], lo[j], hi[j], hi[i]], 1 if i in (1, 3) else 0))
    for verts, hidden in faces:
        f = bm.faces.new(verts)
        f[hid] = hidden
        for l in f.loops:
            l[col] = (0.0, 0.0 if hidden else 1.0, damp(l.vert.co), 1.0)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    merge(bm, main, col, hid, mcol, mhid)


def plan(cracks):
    bl = [Block(r, s) for s in (1, -1) for r in blocks()]
    # at most one crack per face, in a wide block at a readable height
    for side, z_target in cracks:
        cand = [b for b in bl if b.side == side and b.cham[0] and b.cham[2]
                and b.rect[1] - b.rect[0] > 0.9 and abs((b.rect[2] + b.rect[3]) / 2 - z_target) < 0.5]
        b = rng.choice(cand)
        x0, x1, z0, z1 = b.rect
        x = rng.uniform(x0 + 0.3 * (x1 - x0), x0 + 0.7 * (x1 - x0))
        zs = [z0, z0 + (z1 - z0) * 0.36, z0 + (z1 - z0) * 0.66, z1]
        xs = [x, x + rng.uniform(0.04, 0.09), x + rng.uniform(-0.03, 0.03), x + rng.uniform(0.07, 0.13)]
        b.crack = list(zip(xs, zs))
    edges = [(b, e) for b in bl for e in range(4) if b.cham[e] and not (e == 2 and b.rect[3] > HW - 1e-6)]
    target = round(CHIP_FRACTION * len(edges))
    free = [(b, e) for b, e in edges if not (b.crack and e in (0, 2))]
    for b, e in rng.sample(free, target):
        x0, x1, z0, z1 = b.rect
        length = (x1 - x0) if e in (0, 2) else (z1 - z0)
        half = rng.uniform(*CHIP_HALF)
        margin = (half + 0.05) / length
        b.chips[e] = (rng.uniform(margin, 1.0 - margin), half, rng.uniform(CHIP_MIN, CHIP_MAX))
    return bl, target, len(edges)


def box_uv(me):
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        ax = max(range(3), key=lambda i: abs(p.normal[i]))
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            u, w = (c.x, c.y) if ax == 2 else (c.y, c.z) if ax == 0 else (c.x, c.z)
            uv.data[li].uv = (u / TILE, w / TILE)


def ao_uv(obj):
    me = obj.data
    me.uv_layers.new(name="UV_AO")
    me.uv_layers.active = me.uv_layers["UV_AO"]
    hidden = [d.value for d in me.attributes["hidden"].data]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for p in me.polygons:
        p.select = not hidden[p.index]
    for e in me.edges:
        e.select = False
    for v in me.vertices:
        v.select = False
    for p in me.polygons:
        if p.select:
            for vi in p.vertices:
                me.vertices[vi].select = True
            for li in p.loop_indices:
                me.edges[me.loops[li].edge_index].select = True
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    layer = me.uv_layers["UV_AO"].data
    for p in me.polygons:
        for li in p.loop_indices:
            u, w = layer[li].uv
            # hidden faces share one flat texel block in the top-right corner
            layer[li].uv = (0.996, 0.996) if hidden[p.index] else (u * 0.985, w * 0.985)


def material(ao_img, albedo):
    m = bpy.data.materials.new("castle_wall")
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.92
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def tex(img, uvname):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = img
        u = nt.nodes.new("ShaderNodeUVMap")
        u.uv_map = uvname
        nt.links.new(u.outputs["UV"], n.inputs["Vector"])
        return n

    nt.links.new(tex(albedo, "UVMap").outputs["Color"], bsdf.inputs["Base Color"])
    group = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gn = nt.nodes.new("ShaderNodeGroup")
    gn.node_tree = group
    ao = tex(ao_img, "UV_AO")
    nt.links.new(ao.outputs["Color"], gn.inputs["Occlusion"])
    nt.nodes.active = ao
    return m


def bake(obj):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = AO_SAMPLES
    sc.cycles.seed = SEED
    sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = AO_DIST
    temp = []
    for dx in (-G, G):   # neighbours, so the seam shades like a tiled run
        o = bpy.data.objects.new("nb", obj.data)
        o.location.x = dx
        temp.append(o)
    floor = bpy.data.meshes.new("floor")
    floor.from_pydata([(-G, -2, 0), (2 * G, -2, 0), (2 * G, T + 2, 0), (-G, T + 2, 0)], [], [(0, 1, 2, 3)])
    temp.append(bpy.data.objects.new("floor", floor))
    for o in temp:
        sc.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="AO", margin=4, uv_layer="UV_AO", use_clear=True)
    for o in temp:
        bpy.data.objects.remove(o)


def build(name):
    global rng
    seed, cracks = VARIANTS[name]
    rng = random.Random(seed)
    out_path = os.path.join(OUT_DIR, name + ".glb")
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    bl, chips, nedges = plan(cracks)
    bm = bmesh.new()
    col = bm.loops.layers.float_color.new("Col")
    hid = bm.faces.layers.int.new("hidden")
    mortar_bed(bm, col, hid)
    for b in bl:
        b.build(bm, col, hid)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"REPORT {name} visible_tris={tris} chips={chips}/{nedges} cracks={sum(1 for b in bl if b.crack)}")
    for b in bl:
        if b.crack:
            print("REPORT crack side", b.side, "block", [round(a, 3) for a in b.rect])
    if tris + 12 > 2000:
        raise RuntimeError(f"over budget: {tris} + 12 proxy")
    box_uv(me)
    obj = bpy.data.objects.new(name, me)
    sc.collection.objects.link(obj)
    me.color_attributes.active_color_index = 0
    me.color_attributes.render_color_index = 0
    ao_uv(obj)
    me.uv_layers.active = me.uv_layers["UVMap"]
    me.uv_layers["UVMap"].active_render = True

    ao = bpy.data.images.new(name + "_ao", AO_SIZE, AO_SIZE, alpha=False)
    ao.colorspace_settings.name = "Non-Color"
    albedo = bpy.data.images.load(ALBEDO)
    me.materials.append(material(ao, albedo))
    bake(obj)
    px = np.empty(AO_SIZE * AO_SIZE * 4, dtype=np.float32)
    ao.pixels.foreach_get(px)
    px = px.reshape(AO_SIZE, AO_SIZE, 4)
    px[-8:, -8:, :3] = 0.85   # flat texel block for hidden faces and cell-boundary caps
    ao.pixels.foreach_set(px.ravel())
    ao.filepath_raw = os.path.join(HERE, name + "_ao.png")
    ao.file_format = "PNG"
    ao.save()
    ao.pack()

    proxy = bpy.data.meshes.new(name + "-convcolonly")
    proxy.from_pydata(
        [(0, 0, 0), (G, 0, 0), (G, T, 0), (0, T, 0), (0, 0, HW), (G, 0, HW), (G, T, HW), (0, T, HW)], [],
        [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)])
    pobj = bpy.data.objects.new(name + "-convcolonly", proxy)
    sc.collection.objects.link(pobj)

    me.attributes.remove(me.attributes["hidden"])
    bpy.ops.object.select_all(action="SELECT")
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", use_selection=True, export_yup=True,
                              export_image_format="JPEG", export_image_quality=92,
                              export_vertex_color="ACTIVE", export_texcoords=True)
    pobj.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, name + "_worn.blend"))
    print("REPORT wrote", out_path, os.path.getsize(out_path))


for variant in VARIANTS:
    build(variant)
