"""Step 4: skeleton + light mesh + animations -> mage.glb and mage_staff.glb. Background Blender on mage.blend.

    blender -b --factory-startup mage.blend --python assemble.py -- work_folder output_folder

Also saves mage_game.blend here (the game version, to look at) and writes mage_anim.json: what glTF cannot carry
(sprite face, hair under the hat, which movements loop). scripts/import/mage_import.gd reads it.
"""
import json
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

W, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
HERE = "/var/home/ps5/Desktop/testing/art-source/mage_game/"
FPS, LIFT = 24, .045                                 # she stands in her boots
b, f = np.load(W + "/bind.npz"), np.load(W + "/fit.npz")
grip = Vector(json.load(open(HERE + "../mage_staff/grip.json"))["shaft_point"])
order, parents = [str(x) for x in f["order"]], [str(x) for x in f["parents"]]
moves, runs = [str(x) for x in f["names"]], [int(x) for x in f["runs"]]
rec = {m: np.load(f"{W}/rec_{m}.npz") for m in moves}
UP = Matrix(((1, 0, 0), (0, 0, 1), (0, -1, 0))).to_4x4()                                  # Blender's Z up to glTF's Y up


def frame(head, tail, side):
    """Rest place of a new bone: Y along it, Z towards `side`."""
    y = (Vector(tail) - Vector(head)).normalized()
    z = Vector(side) - y * y.dot(Vector(side))
    z = z.normalized() if z.length > 1e-3 else y.orthogonal().normalized()
    m = Matrix((y.cross(z), y, z)).transposed().to_4x4()
    m.translation = head
    return m


rest, length = {}, {}
old = {str(n): m for n, m in zip(rec["Idle"]["names"], rec["Idle"]["rest"])}
for i, m in enumerate(f["body_rest"]):
    rest[order[i]] = Matrix(m.tolist())
seat = {o: f["seat_" + o] for o in order if "seat_" + o in f}
for o in seat:
    p = seat[o]
    c, side = p.mean(0), (0, -1, 0)
    if o == "Hat":
        rest[o], length[o] = Matrix(old["DEF-hat"].tolist()), .12
        continue
    if o[:4] in ("Skir", "Cape", "Hair"):              # hanging: from the top down
        k = np.argsort(p[:, 2])
        n = max(len(p) // 6, 3)
        head, tail = p[k[-n:]].mean(0), p[k[:n]].mean(0)
        side = (c[0], c[1] - .03, 0)
    elif o[:3] in ("Fin", "Thu"):                      # hands point sideways at rest
        k = np.argsort(abs(p[:, 0]))
        n = max(len(p) // 5, 3)
        head, tail, side = p[k[:n]].mean(0), p[k[-n:]].mean(0), (0, 0, 1)
    elif o.startswith("HatTip"):
        a = "DEF-hat_tip.01" if o.endswith("1") else "DEF-hat_tip.03"
        e = "DEF-hat_tip.03" if o.endswith("1") else "DEF-hat_tip.04"
        head = old[a][:3, 3]
        tail = old[e][:3, 3] if o.endswith("1") else old[e][:3, 3] + old[e][:3, 1] * .08
    else:                                              # brim, from the crown to its front edge
        head, tail = old["DEF-hat"][:3, 3], old["DEF-hat"][:3, 3] + np.array((0, -.25, 0))
    rest[o], length[o] = frame(Vector(head), Vector(tail), side), float(np.linalg.norm(tail - head))
for o in seat:                                         # chains: a bone starts where the one above ends
    if o.endswith(".02") and o[:-2] + "01" in rest:
        p = o[:-2] + "01"
        head, tail = rest[p] @ Vector((0, length[p], 0)), rest[o] @ Vector((0, length[o], 0))
        rest[o], length[o] = frame(head, tail, rest[o].col[2].xyz), (tail - head).length
world = {m: [] for m in moves}
at = 0
for m, n in zip(moves, runs):
    for i in range(n):
        world[m].append({o: Matrix(f["moves"][k, at + i].tolist()) @ rest[o] for k, o in enumerate(order)})
    at += n
# the staff's socket: put the prop there without any offset. Its Y runs up the shaft.
inv = {str(n): i for i, n in enumerate(rec["Idle"]["names"])}
rod = Matrix(rec["Idle"]["staff"][0].tolist())
rod0 = Matrix(old["Staff"].tolist()) @ Matrix(rec["Idle"]["bones"][0][inv["Staff"]].tolist()).inverted() @ rod
sock = "WeaponSocket.R"
order.append(sock), parents.append("Hand.R")
rest[sock] = rod0 @ Matrix.Translation(grip) @ UP.inverted()
length[sock] = .1
for m in moves:
    for i, w in enumerate(world[m]):
        w[sock] = Matrix(rec[m]["staff"][i].tolist()) @ Matrix.Translation(grip) @ UP.inverted()

# ---- skeleton
low = {}
with bpy.data.libraries.load(W + "/low.blend") as (a, q):
    q.objects = list(a.objects)
for o in q.objects:
    low[o.name[4:].split(".")[0]] = o
staff = bpy.data.objects["magic crystal staff 3d model"].copy()
staff.data = staff.data.copy()
face_old = bpy.data.objects["Mage_Face"].data
sc = bpy.context.scene
for o in [o for o in bpy.data.objects if o not in low.values() and o is not staff]:
    bpy.data.objects.remove(o)
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
for m in [m for m in bpy.data.materials if m not in list(staff.data.materials)]:
    bpy.data.materials.remove(m)
for i in [i for i in bpy.data.images if not i.name.startswith("staff_color")]:
    bpy.data.images.remove(i)
arm = bpy.data.armatures.new("Mage")
rig = bpy.data.objects.new("Mage", arm)
sc.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
S = Matrix.Translation((0, 0, LIFT))
real = {}
for o, p in zip(order, parents):
    e = arm.edit_bones.new(o)
    e.head, e.tail = (0, 0, 0), (0, max(length.get(o, .1), .02), 0)
    e.matrix = rest[o] if o == "Root" else S @ rest[o]
    if p:
        e.parent = arm.edit_bones[p]
bpy.ops.object.mode_set(mode="OBJECT")
for o in order:
    real[o] = arm.bones[o].matrix_local.copy()
    want = rest[o] if o == "Root" else S @ rest[o]
    assert max(abs(real[o][i][j] - want[i][j]) for i in range(4) for j in range(4)) < 2e-4, o
    rig.pose.bones[o].rotation_mode = "QUATERNION"

# ---- animations: frame 0 to the end; loops repeat their first frame at the end
info = {}
for m in moves:
    loop, n = m != "Death", len(world[m])                                                 # attack, spell and hurt end where they start, but play once in the game
    A = bpy.data.actions.new(m.lower())
    A.use_fake_user = True
    slot = A.slots.new("OBJECT", "Mage")
    bag = A.layers.new("Layer").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    x = np.arange(n + loop)
    for o, p in zip(order, parents):
        q, l = [], []
        for w in world[m]:
            k = (w[p] @ real[p].inverted() @ real[o] if p else real[o]).inverted() @ w[o]
            q.append(k.to_quaternion()), l.append(k.translation[:])
        q, l = np.array(q), np.array(l)
        if o == "Root":
            continue
        for i in range(1, n):
            q[i] *= -1 if q[i] @ q[i - 1] < 0 else 1
        if loop:
            q, l = np.concatenate([q, q[:1] * (-1 if q[0] @ q[-1] < 0 else 1)]), np.concatenate([l, l[:1]])
        for path, y in (("rotation_quaternion", q), ("location", l)):
            if path == "location" and abs(l).max() < 2e-5:
                y = np.zeros((1, 3))
            for i in range(y.shape[1]):
                c = bag.fcurves.new(f'pose.bones["{o}"].{path}', index=i)
                c.keyframe_points.add(len(y))
                c.keyframe_points.foreach_set("co", np.stack([x[:len(y)], y[:, i]], 1).astype(np.float32).ravel())
                for k in c.keyframe_points:
                    k.interpolation = "LINEAR"
                c.update()
    F = rec[m]["face"]

    def steps(y):
        keep = [i for i in range(len(y)) if i == 0 or abs(y[i] - y[i - 1]) > 1e-4]
        return [[round(i / FPS, 5), round(float(y[i]), 4)] for i in keep]
    hat = 1 - F[:, 3]
    info[m.lower()] = dict(loop=m in ("Idle", "Walk", "Jog"), length=(n - 1 + loop) / FPS, eyes=steps(F[:, 0]), brows=steps(F[:, 1]), mouth=steps(F[:, 2]), hat_off=[[round(i / FPS, 5), round(float(h), 4)] for i, h in enumerate(hat) if i == 0 or abs(h - hat[i - 1]) > 1e-4 or (i + 1 < n and abs(hat[i + 1] - h) > 1e-4)])

# ---- one mesh
parts = ("body", "robe", "hair", "hat", "boots", "face")
skin, sprites = bpy.data.materials.new("Mage_Body"), bpy.data.materials.new("Mage_Face")
for m in (skin, sprites):
    m.use_nodes = True
skin.use_backface_culling = False
where = []
for k in parts:
    o, m = low[k], low[k].data
    if not o.users_collection:
        sc.collection.objects.link(o)
    o.matrix_world = Matrix.Identity(4)
    if k == "face":
        iris = m.uv_layers["IrisUV"]
        for p in m.polygons:
            for l in p.loop_indices:
                if p.material_index:                   # tells the shader what this is: under 5 eyes, 10 eyebrows, 20 mouth
                    iris.data[l].uv = (10 * p.material_index, 1)
        iris.name = "Sprite"
    else:
        m.uv_layers.new(name="Sprite", do_init=False)
        m.uv_layers["Sprite"].data.foreach_set("uv", np.zeros(len(m.loops) * 2, np.float32))
    for a in [a.name for a in m.attributes if a.name not in ("position", "UVMap", "Sprite", "sharp_edge", "sharp_face", "material_index", ".edge_verts", ".corner_vert", ".corner_edge")]:
        try:
            m.attributes.remove(m.attributes[a])
        except (RuntimeError, KeyError):
            pass
    m.materials.clear()
    m.materials.append(skin), m.materials.append(sprites)
    for p in m.polygons:
        p.material_index = int(k == "face")
    o.vertex_groups.clear()
    w = f["w_" + k]
    for j, n in enumerate(order[:-1]):
        i = np.nonzero(w[:, j] > 1e-4)[0]
        g = o.vertex_groups.new(name=n)
        for v in i:
            g.add([int(v)], float(w[v, j]), "REPLACE")
    where.append(np.array(b[k + "_loose"]))
for o in bpy.data.objects:
    o.select_set(o in [low[k] for k in parts])
bpy.context.view_layer.objects.active = low["body"]
bpy.ops.object.join()
o = low["body"]
o.name = o.data.name = "MageMesh"
o.data.transform(S)
loose = np.concatenate(where)
assert len(loose) == len(o.data.vertices)
co = np.array([v.co for v in o.data.vertices])
o.shape_key_add(name="Basis")
key = o.shape_key_add(name="HatOff")                   # her hair as it is without the hat
key.data.foreach_set("co", (co + loose).astype(np.float32).ravel())
key.value = 0
o.parent = rig
o.modifiers.new("Armature", "ARMATURE").object = rig
o.data.calc_loop_triangles()
print("MESH", len(o.data.loop_triangles), "triangles", len(o.data.vertices), "points", len(arm.bones), "bones", "materials", [m.name for m in o.data.materials], "uv", [u.name for u in o.data.uv_layers], "loosened hair points", int((np.linalg.norm(loose, axis=1) > 1e-4).sum()))

# ---- the staff, a prop of its own, with its grip in the middle
sc.collection.objects.link(staff)
staff.parent = None
staff.modifiers.clear()
staff.matrix_world = Matrix.Identity(4)
staff.data.transform(Matrix.Translation(-grip))
staff.name = staff.data.name = "MageStaff"
staff.data.materials[0].name, staff.data.materials[1].name = "Staff_Wood", "Staff_Crystal"
sc.render.fps, sc.render.fps_base = FPS, 1
sc.frame_start, sc.frame_end = 0, 128
a = bpy.data.actions["idle"]
rig.animation_data_create()


def export(name, objects, **more):
    for x in bpy.data.objects:
        x.select_set(x in objects)
    bpy.context.view_layer.objects.active = objects[0]
    ok = {p.identifier for p in bpy.ops.export_scene.gltf.get_rna_type().properties}
    opt = dict(filepath=f"{OUT}/{name}.glb", export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_texcoords=True, export_normals=True, export_tangents=False, export_vertex_color="NONE", export_image_format="NONE", export_cameras=False, export_lights=False, export_extras=False)
    opt.update(more)
    print("EXPORT", name, "options unknown here", [k for k in opt if k not in ok], bpy.ops.export_scene.gltf(**{k: v for k, v in opt.items() if k in ok}))


export("mage_staff", [staff], export_animations=False)
staff.hide_set(True)
export("mage", [rig, o], export_skins=True, export_influence_nb=4, export_all_influences=False, export_morph=True, export_morph_normal=True, export_morph_animation=False, export_def_bones=False, export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True, export_frame_step=1,
       export_optimize_animation_size=True, export_optimize_animation_keep_anim_armature=False, export_anim_single_armature=True, export_reset_pose_bones=True, export_rest_position_armature=True, export_current_frame=False, export_nla_strips=False)
json.dump(info, open(f"{OUT}/mage_anim.json", "w"), indent=1)

# ---- a file to look at, with the pictures on
staff.hide_set(False)
staff.parent, staff.parent_type, staff.parent_bone = rig, "BONE", sock
bpy.context.view_layer.update()
staff.matrix_parent_inverse = Matrix.Identity(4)
staff.matrix_basis = Matrix.Translation((0, -arm.bones[sock].length, 0)) @ UP
T = skin.node_tree
p = next(n for n in T.nodes if n.type == "BSDF_PRINCIPLED")
for n, s in (("albedo", "Base Color"), ("normal", "Normal"), ("orm", "Roughness")):
    t = T.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(HERE + f"mage_{n}.png")
    if n != "albedo":
        t.image.colorspace_settings.name = "Non-Color"
    c = t.outputs["Color"]
    if n != "albedo":
        x = T.nodes.new("ShaderNodeNormalMap" if n == "normal" else "ShaderNodeSeparateColor")
        T.links.new(c, x.inputs["Color"])
        c = x.outputs["Normal" if n == "normal" else "Green"]
    T.links.new(c, p.inputs[s])
rig.animation_data.action, rig.animation_data.action_slot = a, a.slots[0]
bpy.data.orphans_purge(do_recursive=True)
for i in bpy.data.images:
    if i.source == "FILE" and not i.packed_file:
        i.pack()
bpy.ops.wm.save_as_mainfile(filepath=HERE + "mage_game.blend", compress=True)
