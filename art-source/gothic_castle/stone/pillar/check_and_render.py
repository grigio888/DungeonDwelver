"""Checks the exported stone pillar against the current worn one and renders both under the same light.

    flatpak run org.blender.Blender -b --factory-startup --python <this file>

Loader, checks, castle_stone.gdshader look and room come from rebuild/doorway_pillar's two check scripts.
Writes checks.json and previews/ here only.
"""

import json
import math
import os

DP = "/var/home/ps5/Desktop/testing/art-source/gothic_castle/rebuild/doorway_pillar"
MINE = "/var/home/ps5/Desktop/testing/art-source/gothic_castle/stone/pillar"
base = open(os.path.join(DP, "check_and_render.py")).read()
worn = open(os.path.join(DP, "check_worn.py")).read()
# moss and grime noise fixed to the piece, not to where it stands, so before and after get the same patches
for a, b in (('new("ShaderNodeNewGeometry")', 'new("ShaderNodeTexCoord")'), ('geo.outputs["Position"]', 'geo.outputs["Object"]')):
    assert worn.count(a) == 1
    worn = worn.replace(a, b)
exec(base[:base.index("report = {}")])
exec(base[base.index("# ---------------------------------------------------------------- scene, in"):base.index("room(5, 5, 1")]
     .replace("os.makedirs(OUT, exist_ok=True)", ""))
exec(worn[worn.index("import random"):worn.index("import bmesh")])
exec(worn[worn.index("def gltf(path)"):worn.index("half = G - T")])
OUT = os.path.join(MINE, "previews")
os.makedirs(OUT, exist_ok=True)

OLD, NEW = "rebuild/worn/cs_pillar_round_7p00", "stone/cs_pillar_round_7p00"
report = {}
_, clean_tree, _ = check("rebuild/cs_pillar_round_7p00")
for key, name in (("before", OLD), ("after", NEW)):
    out, tree, cos = check(name)
    outside = 0.0
    for c in cos:
        p, n, _, dist = clean_tree.find_nearest(c)
        if (c - p).dot(n) > 0:
            outside = max(outside, dist)
    out["furthest_outside_clean_mm"] = round(outside * 1000, 1)
    out["max_radius_below_abacus"] = round(max(math.hypot(c.x, c.y) for c in cos if c.z < 6.6), 4)
    out["shaft_radius_max"] = round(max(math.hypot(c.x, c.y) for c in cos if 0.5 < c.z < 6.2), 4)
    # radius really met by rays from outside, off the joints
    hits = []
    for i in range(72):
        a = math.tau * i / 72
        d = Vector((math.cos(a), math.sin(a), 0))
        for z in (0.7, 1.3, 1.8, 2.6, 3.6, 4.7, 5.7):
            h = tree.ray_cast(d + Vector((0, 0, z)), -d)[0]
            hits.append(math.hypot(h.x, h.y))
    out["shaft_radius_seen_min_mean"] = [round(min(hits), 4), round(sum(hits) / len(hits), 4)]
    j, read = gltf(os.path.join(KIT, name + ".glb"))
    prims = j["meshes"][0]["primitives"]
    col = np.concatenate([read(p["attributes"]["COLOR_0"]) for p in prims])
    pos = np.concatenate([read(p["attributes"]["POSITION"]) for p in prims])
    uv1 = np.concatenate([read(p["attributes"]["TEXCOORD_1"]) for p in prims])
    out["gltf"] = {"node": j["nodes"][0].get("name"), "node_transform": {k: v for k, v in j["nodes"][0].items() if k in ("translation", "rotation", "scale", "matrix")},
                   "mesh": j["meshes"][0]["name"], "attributes": sorted(prims[0]["attributes"]),
                   "materials": [m["name"] for m in j["materials"]], "images": [i["name"] for i in j["images"]],
                   "occlusion_texcoord": [m["occlusionTexture"].get("texCoord") for m in j["materials"]],
                   "vertices": len(pos)}
    out["mask_mean_RGB"] = [round(float(v), 2) for v in col[:, :3].mean(axis=0)]
    out["mask_max_RGB"] = [round(float(v), 2) for v in col[:, :3].max(axis=0)]
    out["damp_above_1p6"] = float(col[pos[:, 1] > 1.6001, 2].max())
    out["uv1_range"] = [round(float(uv1.min()), 3), round(float(uv1.max()), 3)]
    report[key] = out
    print("CHECK", key, json.dumps(out))
json.dump(report, open(os.path.join(MINE, "checks.json"), "w"), indent=1)

exec(worn[worn.index("def masked(m, me"):worn.index('rebuilt("")')])

sun = bpy.data.lights.new("sun", "SUN")
sun.energy, sun.angle = 4.0, 0.03
GAP = 1.5


def pair(masks_only=False, light=(0.93, 0.30, -0.22)):
    """Before at x = 0, after at x = GAP, light grazing from the left."""
    clear()
    library.clear()
    SWAP.clear()
    back.inputs[1].default_value = 0.16
    for name, x in ((OLD, 0), (NEW, GAP)):
        load(name, masks_only)
        plain_put(name, Matrix.Translation((x, 0, 0)))
    o = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(o)
    o.rotation_euler = Vector(light).to_track_quat("-Z", "Y").to_euler()   # Blender axes; the camera is at -Y


m = GAP / 2
pair()
shot("compare_full", (m, 3.5, 15.5), (m, 3.5, 0), 62, (900, 1500))
shot("compare_shaft", (m, 2.4, 4.4), (m, 2.4, 0), 50, (1200, 1000))
shot("compare_base", (m, 1.35, 3.0), (m, 0.62, 0), 42, (1200, 840))
shot("compare_capital", (m, 5.3, 3.4), (m, 6.35, 0), 45, (1200, 840))
shot("compare_joint_close", (m, 2.2, 2.4), (m, 2.08, 0), 46, (1200, 620))
pair(light=(0.93, -0.30, -0.22))
shot("compare_back", (m, 2.4, -4.4), (m, 2.4, 0), 50, (1200, 1000))
pair(True)
shot("compare_masks_RGB", (m, 3.5, 15.5), (m, 3.5, 0), 62, (900, 1500))

# in a room, lit as in play: one warm light carried beside the camera
for tag, name in (("before", OLD), ("after", NEW)):
    clear()
    library.clear()
    SWAP.clear()
    pick.seed(5)
    back.inputs[1].default_value = 0.05
    SWAP["rebuild/cs_wall_2G_doorway"] = "rebuild/worn/cs_wall_2G_doorway"
    SWAP["rebuild/cs_pillar_round_7p00"] = name
    room(6, 6, 2, "cs_pillar_round_7p00")
    lamp((7.4, 1.9, 7.2), 520, 0.1)
    shot("room_torch_" + tag, (7.9, 1.8, 9.0), (4.7, 2.5, 4.5), 22, (900, 900))
    shot("room_torch_near_" + tag, (6.4, 1.8, 6.9), (4.6, 1.75, 4.6), 26, (900, 900))
