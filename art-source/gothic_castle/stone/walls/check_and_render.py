"""Checks every stone wall piece against the piece it replaces and against each other, then renders them assembled.

    flatpak run [--env=SHOTS=run,door] org.blender.Blender -b --factory-startup --python <absolute path of this file>

Writes checks.json and preview/.
"""

import json
import math
import os
import struct

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT = "/var/home/ps5/Desktop/testing"
HERE = os.path.join(ROOT, "art-source/gothic_castle/stone/walls")
KIT = os.path.join(ROOT, "assets/models/castle_kit")
PREV = os.path.join(HERE, "preview")
G, T, HW = 2.3, 0.55, 5.2
OLD = {
    "cs_wall_2p3": "worn/cs_wall_2p3", "cs_wall_2p3_v2": "worn/cs_wall_2p3_v2", "cs_wall_2p3_v3": "worn/cs_wall_2p3_v3",
    "cs_wall_2p3_slit": "cs_wall_2p3_slit", "cs_wall_2p3_niche": "cs_wall_2p3_niche",
    "cs_wall_2G_doorway": "rebuild/worn/cs_wall_2G_doorway", "cs_wall_2G_doorway_v2": "rebuild/worn/cs_wall_2G_doorway_v2",
    "cs_vault_head_2p3": "rebuild/cs_vault_head_2p3", "cs_vault_corridor_end": "rebuild/cs_vault_corridor_end",
}
WALLS = [n for n in OLD if n.startswith("cs_wall_2p3")]
DOORS = [n for n in OLD if "doorway" in n]
os.makedirs(PREV, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
lib = {}


def plain(m, me):
    """The importer multiplies COLOR_0 into the colour; it holds masks. Show the albedo, darkened by AO as in game."""
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    imgs = {"_ao" in n.image.name: n.image for n in nt.nodes if n.type == "TEX_IMAGE"}
    base = bsdf.inputs["Base Color"]
    for l in list(base.links):
        nt.links.remove(l)
    if False not in imgs:                       # the niche's soot
        base.default_value = (0.03, 0.025, 0.02, 1)
        return

    def tex(img, layer):
        t, u = nt.nodes.new("ShaderNodeTexImage"), nt.nodes.new("ShaderNodeUVMap")
        t.image, u.uv_map = img, me.uv_layers[layer].name
        nt.links.new(u.outputs[0], t.inputs["Vector"])
        return t.outputs["Color"]
    colour = tex(imgs[False], 0)
    if True in imgs:
        mix = nt.nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 0.6
        nt.links.new(colour, mix.inputs[1])
        nt.links.new(tex(imgs[True], 1), mix.inputs[2])
        colour = mix.outputs[0]
    nt.links.new(colour, base)


def load(path):
    if path not in lib:
        had = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=f"{KIT}/{path}.glb")
        new = [o for o in bpy.data.objects if o not in had and o.type == "MESH"]
        vis = next(o for o in new if "colonly" not in o.name)
        lib[path] = vis.data
        for m in vis.data.materials:
            plain(m, vis.data)
        for o in new:
            bpy.data.objects.remove(o)
    return lib[path]


def contract(path):
    d = open(f"{KIT}/{path}.glb", "rb").read()
    j = json.loads(d[20:20 + struct.unpack("<I", d[12:16])[0]])
    prims = [p for m in j["meshes"] for p in m["primitives"] if "material" in p]
    return dict(nodes=sorted(n["name"] for n in j["nodes"]),
                moved=[n["name"] for n in j["nodes"] if {"translation", "rotation", "scale", "matrix"} & set(n)],
                materials=[m["name"] for m in j["materials"]],
                rough=[round(m["pbrMetallicRoughness"].get("roughnessFactor", 1), 3) for m in j["materials"]],
                ao=[m["name"] for m in j["materials"] if m.get("occlusionTexture", {}).get("texCoord") == 1],
                attributes=sorted({a for p in prims for a in p["attributes"]}),
                triangles=sum(j["accessors"][p["indices"]]["count"] // 3 for p in prims))


def solids(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-6)
    seen, n, bad = set(), 0, 0
    for f in bm.faces:
        if f in seen:
            continue
        stack, vol, o = [f], 0.0, f.verts[0].co.copy()
        seen.add(f)
        while stack:
            g = stack.pop()
            a, b, c = [v.co - o for v in g.verts]
            vol += a.dot(b.cross(c))
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen:
                        seen.add(h)
                        stack.append(h)
        n += 1
        bad += vol <= 0
    out = dict(solids=n, inside_out=bad, open_edges=sum(len(e.link_faces) % 2 for e in bm.edges),
               slivers=sum(f.calc_area() < 1e-7 for f in bm.faces))
    bm.free()
    return out


def section(me, x, keep):
    """Points of the hewn face on the plane x, with their mask colours."""
    out, ca = {}, me.color_attributes[0]
    for l in me.loops:
        v = me.vertices[l.vertex_index].co
        if abs(v.x - x) < 1e-4 and keep(v):
            c = ca.data[l.index if ca.domain == "CORNER" else l.vertex_index].color
            out.setdefault((round(v.y, 4), round(v.z, 4)), set()).add(tuple(round(k, 2) for k in c))
    return out


def compare(a, b):
    """(farthest unmatched point in mm, points whose colours differ)"""
    far = 0.0
    for p, q in ((a, b), (b, a)):
        keys = np.array(list(q))
        for k in p:
            far = max(far, float(np.sqrt(((keys - np.array(k)) ** 2).sum(1)).min()))
    return round(far * 1000, 2), sum(a[k] != b[k] for k in set(a) & set(b))


def ao_beside(me, x, zs):
    """Baked AO of the room face at x, by height; nan in joints and on broken edges."""
    img = next(n.image for m in me.materials for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and "_ao" in n.image.name)
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    uv, out = me.uv_layers[1].data, []
    for z in zs:
        at, n, i, _ = tree.ray_cast(Vector((x, 3, z)), Vector((0, -1, 0)))
        if at is None or T - at.y > 0.055 or n.y < 0.93:
            out.append(np.nan)
            continue
        p = me.polygons[i]
        a, b, c = [Vector((*uv[l].uv, 0)) for l in p.loop_indices]
        q = barycentric_transform(at, *[me.vertices[v].co for v in p.vertices], a, b, c)
        out.append(px[min(int(q.y * h), h - 1), min(int(q.x * w), w - 1), 0])
    return np.array(out)


report = {}
for name, old in OLD.items():
    a, b = contract(old), contract("stone/" + name)
    me = load("stone/" + name)
    co, was = (np.array([v.co for v in m.vertices]) for m in (me, load(old)))
    r = dict(triangles=b["triangles"], triangles_before=a["triangles"], bbox=[co.min(0).round(3).tolist(), co.max(0).round(3).tolist()],
             bbox_before=[was.min(0).round(3).tolist(), was.max(0).round(3).tolist()], attributes=b["attributes"], ao=b["ao"],
             moved_nodes=b["moved"], **solids(me))
    for k in ("nodes", "materials", "rough"):
        r[k] = "same" if a[k] == b[k] else [a[k], b[k]]
    report[name] = r

room = lambda v: v.y > 0.4705
back = lambda v: v.y < 0.0795
ref = section(load("stone/cs_wall_2p3"), 0.0, room), section(load("stone/cs_wall_2p3"), 0.0, back)
for name in WALLS + DOORS:
    me, w = load("stone/" + name), 2 * G if name in DOORS else G
    r = report[name]["seam_vs_sample (mm, colour differences)"] = {}
    for x in (0.0, w):
        # the doorway's boundary stones run through the wall: compare what lies in front of the mortar
        s = section(me, x, room)
        r[f"room side x={x}"] = compare(s, ref[0])
        odd = [k for k in set(s) & set(ref[0]) if s[k] != ref[0][k]]
        if odd:
            r[f"colour differs x={x}"] = [(k, sorted(s[k]), sorted(ref[0][k])) for k in odd]
        if name in WALLS:
            r[f"back x={x}"] = compare(section(me, x, back), ref[1])
zs = np.linspace(0.3, 4.6, 400)
sample_ao = ao_beside(load("stone/cs_wall_2p3"), G - 0.01, zs), ao_beside(load("stone/cs_wall_2p3"), 0.01, zs)
for name in WALLS + DOORS:
    me, w = load("stone/" + name), 2 * G if name in DOORS else G
    # across the boundary: this piece's edge against the sample wall's facing edge
    d = [ao_beside(me, 0.01, zs) - sample_ao[0], ao_beside(me, w - 0.01, zs) - sample_ao[1]]
    report[name]["ao_step_across_boundary"] = [round(float(np.nanmean(q)), 3) for q in d]
h = load("stone/cs_vault_head_2p3")
report["cs_vault_head_2p3"]["seam_vs_itself"] = compare(section(h, 0.0, room), section(h, G, room))

for name in WALLS + DOORS:
    me = load("stone/" + name)
    tree = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    w = 2 * G if name in DOORS else G
    worst = 0.0
    for x in np.linspace(0.01, w - 0.01, 400):
        hit = tree.ray_cast(Vector((x, 3, HW - 0.001)), Vector((0, -1, 0)))[0]
        d = T - hit.y if hit else 9
        joint = name in WALLS and min(abs(x - G / 4), abs(x - 3 * G / 4)) < 0.05
        if not joint and d > worst and not (name in DOORS and 0.70 < x < w - 0.70):
            worst = d
    report[name]["recess_under_5.2m_mm"] = round(worst * 1000, 1)
    if name in DOORS:
        P, HALF, ARC, S, A = 0, G - T, 8, 4.6, 5.15
        src = open(f"{ROOT}/scripts/dungeon/castle/castle_builder.gd").read()
        point = float(src.split("const VAULT_POINT := ")[1].split()[0])

        def prof(u):
            u = abs(u)
            c = point / (1 + point)
            return 0.0 if u > 0.9999 else math.sqrt((1 - ((u + point) / (1 + point)) ** 2) / (1 - c * c))

        def opening(s):
            k = (s + HALF) / (2 * HALF) * ARC
            i = min(int(k), ARC - 1)
            y = [S + prof(2 * n / ARC - 1) * (A - S) for n in (i, i + 1)]
            return y[0] + (y[1] - y[0]) * (k - i)
        blocked = holes = 0
        for x in np.linspace(0.02, 2 * G - 0.02, 230):
            for z in np.linspace(0.02, HW - 0.02, 260):
                inside = abs(x - G) < HALF - 1e-3 and z < opening(x - G) - 1e-3
                hit = tree.ray_cast(Vector((x, 3, z)), Vector((0, -1, 0)))[0]
                blocked += inside and hit is not None
                holes += not inside and hit is None and abs(x - G) > HALF + 0.09
        xs = [v.co.x for v in me.vertices if v.co.z < 4.5]
        report[name]["opening"] = dict(rays_blocked=int(blocked), holes_in_masonry=int(holes),
                                       clear_width_m=round(min(x for x in xs if x > G) - max(x for x in xs if x < G), 3))
json.dump(report, open(os.path.join(HERE, "checks.json"), "w"), indent=1)
for n, r in report.items():
    print("REPORT", n, json.dumps(r))

# ---------------------------------------------------------------- renders
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "Standard"
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value, bg.inputs["Strength"].default_value = (0.25, 0.27, 0.32, 1), 0.45
only = [s for s in os.environ.get("SHOTS", "").split(",") if s]
masks = bpy.data.materials.new("masks")
masks.use_nodes = True
nt = masks.node_tree
em, at = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeVertexColor")
at.layer_name = load("stone/cs_wall_2p3").color_attributes[0].name
nt.links.new(at.outputs["Color"], em.inputs[0])
nt.links.new(em.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])


def clear():
    for o in list(sc.collection.objects):
        bpy.data.objects.remove(o)


def put(path, x, z=0.0, turn=0, y=0.0, over=None):
    o = bpy.data.objects.new("o", load(path))
    o.matrix_world = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(turn), 4, "Z")
    sc.collection.objects.link(o)
    if over:
        o.data = o.data.copy()
        for i in range(len(o.data.materials)):
            o.data.materials[i] = over


def light(kind, energy, at=None, along=None, color=(1, 1, 1), size=0.05):
    l = bpy.data.lights.new("l", kind)
    l.energy, l.color = energy, color
    if kind == "SUN":
        l.angle = math.radians(1)
    else:
        l.shadow_soft_size = size
    o = bpy.data.objects.new("l", l)
    sc.collection.objects.link(o)
    if at:
        o.location = at
    if along:
        o.rotation_euler = Vector(along).normalized().to_track_quat("-Z", "Y").to_euler()


def shot(w, h, eye, target=None, ortho=None, lens=30):
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = eye
    if ortho:
        cam.data.type, cam.data.ortho_scale = "ORTHO", ortho
    cam.data.lens = lens
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = w, h
    path = os.path.join(PREV, f"_tmp_{os.environ.get('SHOTS', 'all').replace(',', '-')}.png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path)
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    os.remove(path)
    return px.reshape(h, w, 4)


def save(name, panels, down=False):
    if any(p[..., :3].std() < 0.01 for p in panels):
        raise RuntimeError(f"{name}: blank panel")
    row = []
    for p in panels[::-1] if down else panels:
        row += [np.ones((16, p.shape[1], 4) if down else (p.shape[0], 16, 4), dtype=np.float32), p]
    px = np.concatenate(row[1:], axis=0 if down else 1)
    img = bpy.data.images.new(name, px.shape[1], px.shape[0], alpha=True)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw, img.file_format = os.path.join(PREV, name + ".png"), "PNG"
    img.save()
    print("REPORT preview", name, [f"std {p[..., :3].std():.3f}" for p in panels])


RAKE = (-0.72, -0.24, -0.65)
# left to right as seen from the room, which looks along -Y: x falls
RUN = ["cs_wall_2p3_v3", "cs_wall_2p3_niche", "cs_wall_2G_doorway", "cs_wall_2p3_v2", "cs_wall_2p3_slit", "cs_wall_2p3"]
RUN2 = ["cs_wall_2p3_slit", "cs_wall_2p3_v3", "cs_wall_2G_doorway_v2", "cs_wall_2p3", "cs_wall_2p3_v2", "cs_wall_2p3_niche"]


def run(names, new=True, heads=True, over=None):
    """Returns the middle of the doorway."""
    clear()
    x, door = 0.0, 0.0
    for n in names[::-1]:
        put("stone/" + n if new else OLD[n], x, over=over)
        cells = 2 if n in DOORS else 1
        door = x + G if cells == 2 else door
        for i in range(cells):
            if heads:
                put(("stone/" if new else "rebuild/") + "cs_vault_head_2p3", x + i * G, HW, over=over)
        x += cells * G
    if not over:
        light("SUN", 4.5, along=RAKE)
    return door, x


want = lambda n: not only or n in only
if want("run"):
    out = []
    for names, new in ((RUN, False), (RUN, True), (RUN2, True)):
        _, wide = run(names, new)
        out.append(shot(2000, 920, (wide / 2, 12, 3.65), (wide / 2, 0, 3.65), ortho=wide))
    save("run_before_after_after2", out, True)
if want("door"):
    out = []
    for new, names in ((False, RUN), (True, RUN), (True, RUN2)):
        door, _ = run(names, new)
        out.append(shot(900, 1000, (door, 12, 3.0), (door, 0, 3.0), ortho=6.4))
    save("doorway_before_cracked_plain", out)
if want("holes"):
    out = []
    for n in ("cs_wall_2p3_slit", "cs_wall_2p3_niche"):
        for new in (False, True):
            run(["cs_wall_2p3", n, "cs_wall_2p3_v2"], new)
            out.append(shot(700, 900, (1.5 * G, 12, 2.9), (1.5 * G, 0, 2.9), ortho=3.4))
    save("slit_and_niche_before_after", out)
if want("top"):
    out = []
    for new in (False, True):
        door, _ = run(RUN, new)
        out.append(shot(1000, 700, (door - 1.6, 4.2, 3.6), (door - 1.9, 0.5, 5.2), lens=32))
    save("top_edge_and_heads_before_after", out)
if want("corridor"):
    out = []
    for new in (False, True):
        clear()
        kit = "stone/" if new else "rebuild/"
        put("stone/cs_wall_2G_doorway" if new else OLD["cs_wall_2G_doorway"], 0)
        put(kit + "cs_vault_corridor_end", 0, HW)
        for k in range(2):                      # the corridor's walls, seen towards the room
            put("stone/cs_wall_2p3_v2" if new else OLD["cs_wall_2p3_v2"], 0, 0, -90, -k * G)
            put("stone/cs_wall_2p3_v3" if new else OLD["cs_wall_2p3_v3"], 2 * G, 0, 90, -(k + 1) * G)
        for i in range(2):
            put(kit + "cs_vault_head_2p3", i * G, HW)
        light("POINT", 260, (G + 0.9, -2.6, 3.6), color=(1.0, 0.75, 0.5))
        bg.inputs["Strength"].default_value = 0.3
        out.append(shot(900, 1000, (G - 0.3, -4.4, 1.7), (G, 0, 4.3), lens=20))
        bg.inputs["Strength"].default_value = 0.45
    save("corridor_side_before_after", out)
if want("jamb"):
    out = []
    for new in (False, True):
        door, _ = run(RUN, new)
        clear_suns = [o for o in sc.collection.objects if o.type == "LIGHT"]
        for o in clear_suns:
            bpy.data.objects.remove(o)
        light("POINT", 150, (door + 0.7, 1.9, 2.6), color=(1.0, 0.7, 0.42))
        out.append(shot(900, 900, (door + 0.9, 3.4, 1.7), (door - 1.75, 0.3, 3.0), lens=24))
    save("jamb_and_ring_torch_before_after", out)
if want("masks"):
    door, wide = run(RUN, True, True, masks)
    save("masks", [shot(2000, 920, (wide / 2, 12, 3.65), (wide / 2, 0, 3.65), ortho=wide)])
