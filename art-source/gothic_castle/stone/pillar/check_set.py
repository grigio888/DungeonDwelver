"""Checks every stone pillar as exported, then against the room vault GLB of every room and place it can stand in.

    flatpak run org.blender.Blender -b --factory-startup --python <this file> [-- checks]

Writes checks_set.json and previews/set_*.png here only.
"""

import math
import os
import re

MINE = "/var/home/ps5/Desktop/testing/art-source/gothic_castle/stone/pillar"
text = open(os.path.join(MINE, "check_and_render.py")).read()
exec(text[:text.index('OLD, NEW = "rebuild')])         # loaders, check(), gltf(), room helpers, the noise fix in `worn`
from bpy_extras.object_utils import world_to_camera_view  # noqa: E402,F401

FOUND = json.load(open(os.path.join(MINE, "pillars.json")))
REACH = 0.46
report = {}


def vault_tree(nx, nz, cache={}):
    if (nx, nz) not in cache:
        me = load(f"rebuild/cs_room_vault_{nx}x{nz}")["mesh"]
        cache[nx, nz] = BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])
    return cache[nx, nz]


def rim():
    """Points just outside the abacus, all round, with the edges' middles and the corners."""
    n, r = 46, REACH + 0.001
    side = [-r + 2 * r * i / n for i in range(n + 1)]
    return [(s, t) for s in side for t in (-r, r)] + [(t, s) for s in side for t in (-r, r)]


for clean, info in FOUND.items():
    under, top = info["height"] - 0.34, info["top"]
    # the vault as built, over every place this piece may stand in; z = 0 is the spring line, 5.2 m up
    lowest, highest, slab = 9.0, 0.0, 9.0
    for nx, nz, x, z in info["places"]:
        t = vault_tree(nx, nz)
        for a, b in rim():
            p = Vector((x * G + a, -(z * G + b), -1.0))
            hit = t.ray_cast(p, Vector((0, 0, 1)))[0]
            assert hit is not None, (clean, nx, nz, x, z)
            lowest, highest = min(lowest, hit.z + HW), max(highest, hit.z + HW)
        for a in (-0.4, 0, 0.4):                       # upper side of the vault over the abacus
            for b in (-0.4, 0, 0.4):
                hit = t.ray_cast(Vector((x * G + a, -(z * G + b), 6.0)), Vector((0, 0, -1)))[0]
                slab = min(slab, hit.z + HW)
    for name in (clean, clean + "_v2"):
        out, tree, cos = check("stone/" + name)
        out["heights"] = info["heights"]
        out["places"] = len(info["places"])
        out["abacus_under_top"] = [round(under, 4), round(max(c.z for c in cos), 4)]
        out["vault_meets_abacus_between"] = [round(lowest, 4), round(highest, 4)]
        out["top_above_vault_mm"] = round((max(c.z for c in cos) - highest) * 1000, 1)       # < 0: a slit
        out["rib_above_abacus_underside_mm"] = round((lowest - under) * 1000, 1)             # < 0: a rib hangs past it
        out["vault_outside_above_top_mm"] = round((slab - max(c.z for c in cos)) * 1000, 1)
        out["max_radius_below_abacus"] = round(max(math.hypot(c.x, c.y) for c in cos if c.z < under - 0.001), 4)
        # joints: heights where the shaft's skin drops back to the mortar, looked at from 24 sides
        sunk = []
        for k in range(1, 7):
            hits = [tree.ray_cast(Vector((math.cos(a), math.sin(a), 1.04 * k)), Vector((-math.cos(a), -math.sin(a), 0)))[0]
                    for a in (math.tau * i / 24 for i in range(24))]
            if sum(math.hypot(h.x, h.y) < 0.334 for h in hits) == 24:
                sunk.append(round(1.04 * k, 2))
        out["joints_at"] = sunk
        path = os.path.join(KIT, "stone", name + ".glb")
        j, read = gltf(path)
        prims = j["meshes"][0]["primitives"]
        wall = next(p for p in prims if j["materials"][p["material"]]["name"] == "castle_wall")
        skin = read(wall["attributes"]["POSITION"])
        out["shaft_top"] = round(float(skin[:, 1].max()), 3)
        # a wall triangle standing in two of the shader's tone bands, other than behind the necking
        ids = read(wall["indices"]).reshape(-1, 3)
        ys, rad = skin[ids][:, :, 1], np.hypot(skin[ids][:, :, 0], skin[ids][:, :, 2]).max(axis=1)
        band = np.floor((ys + 1e-4) / 1.04), np.floor((ys - 1e-4) / 1.04)
        cross = (band[0].min(axis=1) < band[1].max(axis=1)) & (rad > 0.334) & (ys.min(axis=1) < 6.2)
        neck = min(6.24, under - 0.4151)
        out["faces_crossing_tone_lines_below_neck"] = int((cross & (ys.min(axis=1) < neck - 0.02) & (ys.max(axis=1) < neck)).sum())
        col = np.concatenate([read(p["attributes"]["COLOR_0"]) for p in prims])
        pos = np.concatenate([read(p["attributes"]["POSITION"]) for p in prims])
        out["mask_mean_RGB"] = [round(float(v), 2) for v in col[:, :3].mean(axis=0)]
        out["damp_above_1p6"] = float(col[pos[:, 1] > 1.6001, 2].max())
        core = np.hypot(pos[:, 0], pos[:, 2]) < 0.329                                         # hidden mortar, same mask value
        deep = (col[:, 0] < 0.002) & (col[:, 1] > 0.998)                                      # the bottom of a crack
        out["mortar_points_in_drum"] = int((deep & core & (pos[:, 1] > 1.09) & (pos[:, 1] < 2.03)).sum())
        deep &= ~core
        out["crack_points_drum_plinth"] = [int((deep & (pos[:, 1] > 1.09) & (pos[:, 1] < 2.03)).sum()), int((deep & (pos[:, 1] < 0.26)).sum())]
        out["gltf"] = [j["nodes"][0]["name"], j["meshes"][0]["name"], [m["name"] for m in j["materials"]],
                       [i["name"] for i in j["images"]], [m["occlusionTexture"].get("texCoord") for m in j["materials"]],
                       sorted(prims[0]["attributes"]), len(pos)]
        out["icc_profile"] = b"ICC_PROFILE" in open(path, "rb").read()
        report[name] = out
        print("CHECK", name, json.dumps({k: v for k, v in out.items() if k not in ("nodes", "gltf", "materials")}))
        names_ok = out["gltf"][:4] == [name, name, ["castle_wall", "castle_trim"], [name + "_ao", "castle_masonry_albedo"]]
        bad = [k for k, ok in {
            "names": names_ok, "closed": not out["open_or_non_manifold_edges"], "inverted": not out["inverted_solids"],
            "degenerate": not out["degenerate_triangles"], "tris": out["triangles"] <= 3000, "radius": out["max_radius_below_abacus"] <= 0.4501,
            "slit": out["top_above_vault_mm"] > 0, "ribs": out["rib_above_abacus_underside_mm"] > 0, "poke": out["vault_outside_above_top_mm"] > 0,
            "joints": sunk == [1.04, 2.08, 3.12, 4.16, 5.2], "bands": not out["faces_crossing_tone_lines_below_neck"],
            "damp": out["damp_above_1p6"] == 0, "cracks": all(n > 0 for n in out["crack_points_drum_plinth"]) if name == clean else not any(out["crack_points_drum_plinth"]),
            "jpeg": not out["icc_profile"]}.items() if not ok]
        print("RESULT", name, bad or "all good")
json.dump(report, open(os.path.join(MINE, "checks_set.json"), "w"), indent=1)

if "checks" in os.sys.argv:                            # -- checks: no renders
    raise SystemExit

# ---------------------------------------------------------------- look

exec(worn[worn.index("def masked(m, me"):worn.index('rebuilt("")')])
sun = bpy.data.lights.new("sun", "SUN")
sun.energy, sun.angle = 4.0, 0.03


def fresh(ambient):
    clear()
    library.clear()
    SWAP.clear()
    back.inputs[1].default_value = ambient


def lineup(light):
    fresh(0.16)
    for i, name in enumerate(report):
        load("stone/" + name)
        plain_put("stone/" + name, Matrix.Translation((i * 1.25, 0, 0)))
    o = bpy.data.objects.new("sun", sun)
    scene.collection.objects.link(o)
    o.rotation_euler = Vector(light).to_track_quat("-Z", "Y").to_euler()


mid = (len(report) - 1) * 1.25 / 2
lineup((0.93, 0.30, -0.22))
shot("set_lineup", (mid, 3.6, 34), (mid, 3.6, 0), 62, (2000, 900))
shot("set_capitals", (mid, 6.2, 34), (mid, 6.35, 0), 66, (2000, 330))
lineup((0.93, -0.30, -0.22))
shot("set_cracked_side", (mid, 2.0, -34), (mid, 2.0, 0), 66, (2000, 500))


def vaulted(nx, nz, clean, x, z, eye, to, tag, lens=26, power=160):
    """The pillar in its place under the real vault, one warm light by the camera."""
    fresh(0.06)
    plain_put(f"rebuild/cs_room_vault_{nx}x{nz}", Matrix.Translation((0, HW, 0)))
    for px, pz in {(a, b) for h in FOUND.values() for n, m, a, b in h["places"] if (n, m) == (nx, nz)}:
        name = next(k for k, h in FOUND.items() if [nx, nz, px, pz] in h["places"])
        plain_put("stone/" + name + ("" if (px, pz) == (x, z) else "_v2"), Matrix.Translation((px * G, 0, pz * G)))
    for cx in range(nx):
        for cz in range(nz):
            for d, (dx, dz) in enumerate(DIRS):
                if not (0 <= cx + dx < nx and 0 <= cz + dz < nz):
                    slot("stone/cs_wall_2p3", ((cx + 0.5) * G, 0, (cz + 0.5) * G), DIRS[d], (-G / 2, 0, G / 2))
                    slot("stone/cs_vault_head_2p3", ((cx + 0.5) * G, HW, (cz + 0.5) * G), DIRS[d], (-G / 2, 0, G / 2))
            put("cs_floor_flag_2p3", Matrix.Translation((cx * G, 0, (cz + 1) * G)))
    at = Vector((x * G, 0, z * G))
    lamp(at + Vector(eye) + Vector((0.5, 0.3, 0.0)), power, 0.1)
    shot(tag, at + Vector(eye), at + Vector(to), lens, (900, 700))


for clean, info in FOUND.items():
    nx, nz, x, z = info["places"][0]
    vaulted(nx, nz, clean, x, z, (1.5, 5.3, 1.9), (0, info["height"] - 0.45, 0), "set_meets_vault_" + clean[-4:])
nx, nz, x, z = FOUND["cs_pillar_round_7p20"]["places"][0]
vaulted(10, 10, None, 2, 2, (9.0, 1.8, 12.0), (3.0, 3.4, 2.0), "set_room_10x10", 20, 2600)
