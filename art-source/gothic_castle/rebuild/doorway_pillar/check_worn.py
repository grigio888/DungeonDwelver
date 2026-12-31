"""Checks the worn doorway and pillars as exported, then renders them among the worn walls and floors.

    flatpak run org.blender.Blender -b --factory-startup --python <this file>

The material follows castle_stone.gdshader's masked kit path (same strengths; its own noise). Writes
worn/checks.json and previews/worn_*.png.
"""

import json
import math
import os
import random
import struct

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = "/var/home/ps5/Desktop/testing/art-source/gothic_castle/rebuild/doorway_pillar"
base = open(os.path.join(HERE, "check_and_render.py")).read()
exec(base[:base.index("report = {}")])                                       # load(), check(), formulas
exec(base[base.index("# ---------------------------------------------------------------- scene, in"):base.index('room(5, 5, 1')])
NAMES = [n + v for n in ["cs_wall_2G_doorway"] + list(PILLARS) for v in ("", "_v2")]


def gltf(path):
    """Accessor reader for a GLB: what Godot gets, not what Blender makes of it."""
    d = open(path, "rb").read()
    n = struct.unpack("<I", d[12:16])[0]
    j, blob = json.loads(d[20:20 + n]), d[28 + n:]

    def read(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[a["componentType"]]
        width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        x = np.frombuffer(blob, t, a["count"] * width, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, width)
        return x / np.iinfo(t).max if a.get("normalized") else x
    return j, read


half = G - T
collider = [(G - half + 2 * half * i / C["ARC"], C["DOOR_SPRING"] + profile(2 * i / C["ARC"] - 1) * (C["DOOR_APEX"] - C["DOOR_SPRING"]))
            for i in range(int(C["ARC"]) + 1)]
report = {}
for name in NAMES:
    clean = name.replace("_v2", "")
    out, tree, cos = check("rebuild/worn/" + name)
    was, clean_tree, _ = check("rebuild/" + clean)
    out["bbox_clean"] = [was["bbox_min"], was["bbox_max"]]
    # how far worn points lie inside (+) or outside (-) the clean stone's surface
    inside = []
    for c in cos:
        p, n, _, dist = clean_tree.find_nearest(c)
        inside.append(dist if (c - p).dot(n) < 0 else -dist)
    out["furthest_outside_clean_mm"] = round(-min(inside) * 1000, 1)
    j, read = gltf(os.path.join(KIT, "rebuild/worn", name + ".glb"))
    prims = j["meshes"][0]["primitives"]
    col = np.concatenate([read(p["attributes"]["COLOR_0"]) for p in prims])
    pos = np.concatenate([read(p["attributes"]["POSITION"]) for p in prims])
    uv1 = np.concatenate([read(p["attributes"]["TEXCOORD_1"]) for p in prims])
    out["vertices_in_glb"] = len(pos)
    out["mask_max_RGB"] = [round(float(v), 2) for v in col[:, :3].max(axis=0)]
    out["mask_mean_RGB"] = [round(float(v), 2) for v in col[:, :3].mean(axis=0)]
    out["damp_at_floor_mean"] = round(float(col[pos[:, 1] < 0.02, 2].mean()), 2)
    want = np.clip(1 - pos[:, 1] / 1.6, 0, 1) ** 1.3
    band = (want > 0.05) & (want < 0.7)
    out["damp_over_curve_mean"] = round(float((col[band, 2] / want[band]).mean()), 2)
    out["damp_above_1p6"] = float(col[pos[:, 1] > 1.6001, 2].max())
    out["uv1_range"] = [round(float(uv1.min()), 3), round(float(uv1.max()), 3)]
    out["occlusion"] = [(m["name"], m["occlusionTexture"].get("texCoord"),
                         j["images"][j["textures"][m["occlusionTexture"]["index"]]["source"]]["name"],
                         round(m["pbrMetallicRoughness"]["roughnessFactor"], 2)) for m in j["materials"]]
    ao = bpy.data.images.load(os.path.join(HERE, "worn", name + "_ao.png"))
    px = np.array(ao.pixels[:]).reshape(-1, 4)[:, 0]
    out["ao_mean_std"] = [round(float(px.mean()), 3), round(float(px.std()), 3)]
    if "doorway" in name:
        blocked = 0
        for i in range(231):
            for k in range(261):
                x, z = 0.01 + (2 * G - 0.02) * i / 230, 0.02 + (HW - 0.04) * k / 260
                if abs(x - G) > half - 1e-3:
                    continue
                q = next(q for q in range(len(collider) - 1) if x <= collider[q + 1][0])
                (xa, za), (xb, zb) = collider[q], collider[q + 1]
                if z < za + (zb - za) * (x - xa) / (xb - xa) - 1e-3:
                    blocked += tree.ray_cast(Vector((x, 3, z)), Vector((0, -1, 0)))[0] is not None
        out["rays_blocked_in_opening"] = blocked
        # looking up at the arch from inside the opening: stone, and mortar only in the joints
        me = load("rebuild/worn/" + name)["mesh"]
        whole = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
        seen = []
        for y in (0.15, 0.275, 0.4):
            for k in range(1, 400):
                x = G - half + 2 * half * k / 400
                hit = whole.ray_cast(Vector((x, y, 4.3)), Vector((0, 0, 1)))[2]
                seen.append(hit is not None and me.materials[me.polygons[hit].material_index].name.startswith("castle_wall"))
        out["soffit_showing_mortar"] = round(sum(seen) / len(seen), 3)
    report[name] = out
    print("CHECK", name, json.dumps(out))
json.dump(report, open(os.path.join(HERE, "worn", "checks.json"), "w"), indent=1)


# ---------------------------------------------------------------- look

def masked(m, me, masks_only=False):
    """Shade an imported kit material as castle_stone.gdshader does with masks_enabled."""
    nt = m.node_tree
    images = [n.image for n in nt.nodes if n.type == "TEX_IMAGE" and n.image]
    albedo = next(i for i in images if "albedo" in i.name)
    ao = next((i for i in images if "_ao" in i.name), None)
    nt.nodes.clear()
    new, link = nt.nodes.new, nt.links.new
    bsdf, out = new("ShaderNodeBsdfPrincipled"), new("ShaderNodeOutputMaterial")
    bsdf.inputs["Roughness"].default_value = 0.92
    link(bsdf.outputs[0], out.inputs[0])

    def image(img, layer):
        t, u = new("ShaderNodeTexImage"), new("ShaderNodeUVMap")
        t.image, u.uv_map = img, layer
        link(u.outputs[0], t.inputs[0])
        return t.outputs[0]

    def op(kind, a, b=None, c=None):
        n = new("ShaderNodeMath")
        n.operation = kind
        for s, v in zip(n.inputs, (a, b, c)):
            if v is not None:
                s.default_value = v if isinstance(v, (int, float)) else 0
                if not isinstance(v, (int, float)):
                    link(v, s)
        return n.outputs[0]

    def step(lo, hi, v):
        n = new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        link(v, n.inputs["Value"])
        n.inputs["From Min"].default_value, n.inputs["From Max"].default_value = lo, hi
        return n.outputs[0]

    def mix(a, b, fac):
        n = new("ShaderNodeMix")
        n.data_type = "RGBA"
        socket = [s for s in n.inputs if s.type == "RGBA"]
        for s, v in ((socket[0], a), (socket[1], b)):
            if isinstance(v, tuple):
                s.default_value = v
            else:
                link(v, s)
        link(fac, n.inputs[0])
        return next(s for s in n.outputs if s.type == "RGBA")

    def scale(c, k, add=0.0):
        n = new("ShaderNodeVectorMath")
        n.operation = "MULTIPLY_ADD"
        link(c, n.inputs[0])
        if isinstance(k, float):
            n.inputs[1].default_value = (k, k, k)
        else:
            link(k, n.inputs[1])
        n.inputs[2].default_value = (add, add, add)
        return n.outputs[0]

    colour = image(albedo, me.uv_layers[0].name)
    if me.color_attributes:
        attr, sep = new("ShaderNodeVertexColor"), new("ShaderNodeSeparateColor")
        attr.layer_name = me.color_attributes[0].name
        link(attr.outputs[0], sep.inputs[0])
        edge, cavity, wet = sep.outputs
        if masks_only:
            e = new("ShaderNodeEmission")
            link(attr.outputs[0], e.inputs[0])
            link(e.outputs[0], out.inputs[0])
            return
        geo, noise = new("ShaderNodeNewGeometry"), new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.2
        noise.inputs["Distortion"].default_value = 0.5
        link(geo.outputs["Position"], noise.inputs["Vector"])
        breakup = noise.outputs[0]
        colour = mix(colour, scale(colour, 1.3, 0.02), op("MULTIPLY", edge, 0.3))
        colour = scale(colour, op("SUBTRACT", 1.0, op("MULTIPLY", op("MULTIPLY", cavity, 0.4 * 0.45), step(0.3, 0.7, breakup))))
        colour = mix(colour, (0.06, 0.055, 0.05, 1), op("MULTIPLY", op("MULTIPLY", op("MULTIPLY", cavity, cavity),
                     step(0.45, 0.8, op("SUBTRACT", 1.0, breakup))), 0.5))
        colour = scale(colour, op("SUBTRACT", 1.0, op("MULTIPLY", wet, 0.3)))
        colour = mix(colour, (0.13, 0.17, 0.08, 1), op("MULTIPLY", op("MULTIPLY", wet, step(0.45, 0.7, breakup)), 0.7))
    if ao:
        ao.colorspace_settings.name = "Non-Color"
        colour = scale(colour, image(ao, me.uv_layers[1].name))
    link(colour, bsdf.inputs["Base Color"])


plain_load = load
SWAP = {}


def load(name, masks_only=False):
    path = SWAP.get(name, name)
    fresh = path not in library
    data = plain_load(path)
    if fresh:
        for m in data["mesh"].materials:
            masked(m, data["mesh"], masks_only)
    return data


library.clear()
pick = random.Random(5)
plain_put = put


def put(name, transform):
    """Walls and floors come from the existing worn variants, mixed as the generator would."""
    if name == "cs_wall_2p3":
        name = "worn/" + pick.choice(["cs_wall_2p3", "cs_wall_2p3_v2", "cs_wall_2p3_v3"])
    elif name == "cs_floor_flag_2p3":
        name = "worn/" + pick.choice(["cs_floor_flag_2p3", "cs_floor_flag_2p3_v2", "cs_floor_flag_2p3_v3"])
    plain_put(name, transform)


door = 2 * G


def rebuilt(v):
    SWAP.clear()
    for n in ["cs_wall_2G_doorway"] + list(PILLARS):
        SWAP["rebuild/" + n] = f"rebuild/worn/{n}{v}"


rebuilt("")
room(5, 5, 1, "cs_pillar_round_7p10")
lamp((2.6, 3.4, 5.0), 420)
lamp((9.2, 3.2, 8.6), 420)
lamp((door + 0.9, 3.0, -4.2), 160)
lamp((6.2, 1.6, 2.6), 60, 0.2)
shot("worn_doorway_from_room", (door + 0.7, 1.7, 5.2), (door - 0.1, 2.9, 0), 18)
shot("worn_doorway_from_corridor", (door - 0.5, 1.8, -5.6), (door, 3.4, 0), 20)
shot("worn_doorway_arch_close", (door + 1.3, 3.0, 3.0), (door - 0.4, 4.75, 0.3), 26)
shot("worn_doorway_jamb_crack", (door + 1.3, 1.7, 2.6), (door + 2.05, 1.75, 0.5), 30)
shot("worn_pillars_in_room", (10.4, 1.8, 10.2), (4.2, 3.7, 4.0), 18, (800, 1000))
clear()

# line-ups: clean, worn, uncracked worn; then the masks as colour
sun = bpy.data.lights.new("sun", "SUN")
sun.energy, sun.angle = 3.0, 0.1


def lineup(masks_only):
    SWAP.clear()
    library.clear()
    clear()
    back.inputs[1].default_value = 0.6
    o = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(o)
    o.rotation_euler = Vector((0.7, -0.75, -0.6)).to_track_quat("-Z", "Y").to_euler()
    row = [("rebuild/cs_wall_2G_doorway", 0), ("rebuild/worn/cs_wall_2G_doorway", 5), ("rebuild/worn/cs_wall_2G_doorway_v2", 10),
           ("rebuild/cs_pillar_round_7p10", 16), ("rebuild/worn/cs_pillar_round_7p10", 17.6),
           ("rebuild/worn/cs_pillar_round_7p10_v2", 19.2)]
    for name, x in row:
        load(name, masks_only)
        plain_put(name, Matrix.Translation((x, 0, 0)))


lineup(False)
shot("worn_lineup", (9.9, 3.4, -21.0), (9.9, 3.4, 0), 34, (1500, 640))
shot("worn_pillar_shaft_crack", (17.6 + 1.15, 1.65, -1.7), (17.6 + 0.1, 1.5, 0), 34, (640, 900))
shot("worn_pillar_base", (17.6 + 0.3, 1.2, -1.9), (17.6, 0.45, 0), 34)
shot("worn_pillar_v2_base", (19.2 + 0.3, 1.2, -1.9), (19.2, 0.45, 0), 34)
shot("worn_pillar_capital", (17.6 + 0.9, 5.4, -2.6), (17.6, 6.55, 0), 34)
lineup(True)
shot("worn_masks_RGB", (9.9, 3.4, -21.0), (9.9, 3.4, 0), 34, (1500, 640))
