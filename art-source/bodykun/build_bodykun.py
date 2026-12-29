"""bodykun rig, clips and props, built from assets/models/bodykun_placeholder.glb.

Run inside the live Blender session, one stage at a time:
    exec(open(PATH).read()); run("rig"); run("anim"); run("props"); run("export")

Units: the placeholder's own Blender units. The character is 60.446 units tall and
represents 2.5 m, so 1 m = M units. Keeping the placeholder frame means the existing
Player/Model transform in scenes/debug_level.tscn (scale 0.0413593, yaw 180 deg) still
gives the 2.5 m height. Feet sit at z = 0 (sole near z -0.43, as in the placeholder).
Forward is -Y (Godot +Z). Character right = -X, left = +X.
"""
import bpy
import bmesh
import math
from mathutils import Vector, Quaternion

ROOT = "/var/home/ps5/Desktop/testing"
SRC = ROOT + "/art-source/bodykun"
OUT = ROOT + "/assets/models"
SCENE = "Scene"
RIG = "bodykun_rig"
MESH = "bodykun"
PARTS = ["bust", "core", "fingers", "foot", "hands", "head", "lowerarms",
         "neck", "shins", "thigh", "trunk", "upperarms"]
M = 60.446 / 2.5          # Blender units per metre
FPS = 60
ZA = 2.8                  # ankle height when planted (sole lands at about -0.43)
HIP_REST = 31.5           # thigh pivot height at rest
TAU = 2.0 * math.pi
SOCKETS = ("WeaponSocket.R", "TorchSocket.L")


def _bones():
    b = [
        ("Root", None, (0, 0, 0), (0, 0, 4)),
        ("Hips", "Root", (0, -0.6, 30.5), (0, -0.6, 36.0)),
        ("Spine", "Hips", (0, -0.6, 36.0), (0, -1.0, 42.0)),
        ("Chest", "Spine", (0, -1.0, 42.0), (0, -1.1, 48.0)),
        ("Neck", "Chest", (0, -1.1, 48.5), (0, -1.1, 52.5)),
        ("Head", "Neck", (0, -1.1, 52.5), (0, -1.5, 60.0)),
    ]
    for s, sd in ((1, "L"), (-1, "R")):
        b += [
            ("UpperArm." + sd, "Chest", (s * 4.0, 0.0, 46.5), (s * 12.0, -0.6, 40.6)),
            ("LowerArm." + sd, "UpperArm." + sd, (s * 12.0, -0.6, 40.6), (s * 16.5, -3.6, 36.3)),
            ("Hand." + sd, "LowerArm." + sd, (s * 16.5, -3.6, 36.3), (s * 19.2, -4.6, 34.0)),
            ("Thigh." + sd, "Hips", (s * 3.5, -0.6, 31.5), (s * 3.6, -0.6, 18.0)),
            ("Shin." + sd, "Thigh." + sd, (s * 3.6, -0.6, 18.0), (s * 3.6, -0.6, ZA)),
            ("Foot." + sd, "Shin." + sd, (s * 3.6, -0.6, ZA), (s * 3.7, -6.5, 0.0)),
        ]
    b += [
        ("WeaponSocket.R", "Hand.R", (-17.4, -4.6, 35.2), (-17.4, -4.6, 39.2)),
        ("TorchSocket.L", "Hand.L", (17.4, -4.6, 35.2), (17.4, -4.6, 39.2)),
    ]
    return b


BONES = _bones()
PARENT = {n: p for n, p, _, _ in BONES}
FULL_SET = [n for n in PARENT if n not in ("Root",) + SOCKETS]
REST = {}          # filled by load_rest(): name -> dict(q, dir, length)
ERR = {"max_reach": 0.0, "clamped": 0}


# --------------------------------------------------------------------------- helpers
def _scene():
    scn = bpy.data.scenes[SCENE]
    win = bpy.context.window_manager.windows[0]
    if win.scene != scn:
        win.scene = scn
    return scn


def group_for(part, x):
    side = "L" if x >= 0 else "R"
    fixed = {"trunk": "Hips", "core": "Spine", "bust": "Chest", "neck": "Neck", "head": "Head"}
    if part in fixed:
        return fixed[part]
    if part == "upperarms":
        return "UpperArm." + side
    if part == "lowerarms":
        return "LowerArm." + side
    if part in ("hands", "fingers"):
        return "Hand." + side
    if part == "thigh":
        return "Thigh." + side
    if part == "shins":
        return "Shin." + side
    if part == "foot":
        return "Foot." + side
    raise KeyError(part)


def load_rest():
    ao = bpy.data.objects[RIG]
    REST.clear()
    for b in ao.data.bones:
        d = b.tail_local - b.head_local
        REST[b.name] = {"q": b.matrix_local.to_quaternion(), "dir": d.normalized(), "length": d.length}
    return ao


def rx(deg):
    return Quaternion(Vector((1, 0, 0)), math.radians(deg))


def rz(deg):
    return Quaternion(Vector((0, 0, 1)), math.radians(deg))


def arm_dir(s, fwd, out):
    """Upper/lower arm direction. fwd: degrees from straight down toward forward (-Y).
    out: degrees outward (positive = away from the body on both sides)."""
    f = math.radians(fwd)
    o = math.radians(out)
    return Vector((s * math.sin(o), -math.sin(f) * math.cos(o), -math.cos(f) * math.cos(o))).normalized()


def arm_quats(side, up, lo):
    s = 1 if side == "L" else -1
    du = arm_dir(s, up[0], up[1])
    dl = arm_dir(s, lo[0], lo[1])
    ua, la, ha = "UpperArm." + side, "LowerArm." + side, "Hand." + side
    return {
        ua: REST[ua]["dir"].rotation_difference(du),
        la: REST[la]["dir"].rotation_difference(dl),
        ha: REST[ha]["dir"].rotation_difference(dl),
    }


def pose(hipz=HIP_REST - 3.5 + 0.0, ankR=(0.0, ZA), ankL=(0.0, ZA), L=None, R=None,
         spine=0.0, chest=(0.0, 0.0), head=(0.0, 0.0)):
    """Keyable pose: absolute (armature-space) rotations for listed bones, plus
    hip height and ankle targets (forward u, height z) for the planted-foot IK."""
    D = {"Spine": rx(spine), "Chest": rx(chest[0]) @ rz(chest[1]),
         "Head": rz(head[1]) @ rx(head[0])}
    if L is not None:
        D.update(arm_quats("L", L[0], L[1]))
    if R is not None:
        D.update(arm_quats("R", R[0], R[1]))
    return {"hipz": hipz, "ankR": ankR, "ankL": ankL, "D": D}


def smooth(s):
    return s * s * (3.0 - 2.0 * s)


def keyed(keys):
    """keys: list of (time_s, pose). Smoothstep between keys, slerp for rotations."""
    def fn(t):
        for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
            if t0 <= t <= t1:
                s = smooth((t - t0) / (t1 - t0)) if t1 > t0 else 0.0
                D = {k: p0["D"][k].slerp(p1["D"][k], s) for k in p0["D"] if k in p1["D"]}
                lerp2 = lambda a, b: (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)
                return {"hipz": p0["hipz"] + (p1["hipz"] - p0["hipz"]) * s,
                        "ankR": lerp2(p0["ankR"], p1["ankR"]),
                        "ankL": lerp2(p0["ankL"], p1["ankL"]), "D": D}
        return keys[-1][1]
    return fn


def gait(T, beta, stride_m, lift, hip_fn, arm_amp, flex, lean, twist):
    """Planted-foot gait. Stance: ankle slides back at exactly the walk/run speed
    (2A / (beta*T) = stride / T), so the foot is fixed in the world while the body moves.
    Swing: ankle arcs forward. Hip height from hip_fn(phase)."""
    S = stride_m * M
    A = beta * S / 2.0

    def foot(pf):
        if pf < beta:
            q = pf / beta
            return A - 2.0 * A * q, ZA
        q = (pf - beta) / (1.0 - beta)
        e = 0.5 - 0.5 * math.cos(math.pi * q)
        return -A + 2.0 * A * e, ZA + lift * math.sin(math.pi * q)

    def fn(t):
        p = (t / T) % 1.0
        uR, zR = foot(p)
        uL, zL = foot((p + 0.5) % 1.0)
        fR = -arm_amp * math.cos(TAU * p)   # right arm back while right leg forward
        fL = arm_amp * math.cos(TAU * p)
        return pose(hipz=hip_fn(p), ankR=(uR, zR), ankL=(uL, zL),
                    L=((fL, 8), (fL + flex, 4)), R=((fR, 8), (fR + flex, 4)),
                    spine=lean * 0.5, chest=(lean, -twist * math.cos(TAU * p)))
    return fn


def leg_ik(hipz, ua, za):
    """Planar two-bone IK in the sagittal plane. Returns thigh and shin forward angles (rad)."""
    Lt = REST["Thigh.R"]["length"]
    Ls = REST["Shin.R"]["length"]
    dx, dz = ua, za - hipz
    dist = math.hypot(dx, dz)
    dc = min(max(dist, abs(Lt - Ls) + 1e-4), Lt + Ls - 1e-4)
    if dc != dist:
        ERR["clamped"] += 1
    ERR["max_reach"] = max(ERR["max_reach"], dist / (Lt + Ls))
    cg = max(-1.0, min(1.0, (Lt * Lt + dc * dc - Ls * Ls) / (2.0 * Lt * dc)))
    g = math.acos(cg)
    th = math.atan2(dx, -dz) + g
    ku, kz = Lt * math.sin(th), hipz - Lt * math.cos(th)
    al = math.atan2(ua - ku, -(za - kz))
    return th, al


def absD(name, D):
    while name is not None:
        if name in D:
            return D[name]
        name = PARENT[name]
    return Quaternion()


def write_action(ao, name, frames, fn, keyed_set, full_body):
    act = bpy.data.actions.new(name)
    if ao.animation_data is None:
        ao.animation_data_create()
    ao.animation_data.action = act
    for pb in ao.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector()
    for f in range(frames + 1):
        P = fn(f / FPS)
        D = dict(P["D"])
        if full_body:
            thR, alR = leg_ik(P["hipz"], *P["ankR"])
            thL, alL = leg_ik(P["hipz"], *P["ankL"])
            for sd, th, al in (("R", thR, alR), ("L", thL, alL)):
                D["Thigh." + sd] = REST["Thigh." + sd]["dir"].rotation_difference(
                    Vector((0.0, -math.sin(th), -math.cos(th))))
                D["Shin." + sd] = REST["Shin." + sd]["dir"].rotation_difference(
                    Vector((0.0, -math.sin(al), -math.cos(al))))
                D["Foot." + sd] = Quaternion()
            D["Hips"] = Quaternion()
        for b in keyed_set:
            Dc = absD(b, D)
            Dp = absD(PARENT[b], D) if PARENT[b] else Quaternion()
            q = REST[b]["q"].inverted() @ (Dp.inverted() @ Dc) @ REST[b]["q"]
            pb = ao.pose.bones[b]
            pb.rotation_quaternion = q
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if b == "Hips" and full_body:
                pb.location = REST["Hips"]["q"].inverted() @ Vector((0, 0, P["hipz"] - HIP_REST))
                pb.keyframe_insert(data_path="location", frame=f)
    ao.animation_data.action = act
    return act


# --------------------------------------------------------------------------- stages
def stage_rig():
    scn = _scene()
    for nm in (MESH, RIG):
        o = bpy.data.objects.get(nm)
        if o is not None:
            bpy.data.objects.remove(o, do_unlink=True)
    parts = [bpy.data.objects[p] for p in PARTS]
    # rigid skinning: every vertex in exactly one bone group, weight 1.0
    for o in parts:
        groups = {}
        for v in o.data.vertices:
            b = group_for(o.name, v.co.x)
            if b not in groups:
                groups[b] = o.vertex_groups.get(b) or o.vertex_groups.new(name=b)
            groups[b].add([v.index], 1.0, "REPLACE")
    ad = bpy.data.armatures.new(RIG)
    ao = bpy.data.objects.new(RIG, ad)
    scn.collection.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, h, t in BONES:
        eb = ad.edit_bones.new(name)
        eb.head = Vector(h)
        eb.tail = Vector(t)
        if parent:
            eb.parent = ad.edit_bones[parent]
        if name in SOCKETS:
            eb.align_roll(Vector((0, -1, 0)))
    bpy.ops.object.mode_set(mode="OBJECT")
    base = parts[0]
    bpy.ops.object.select_all(action="DESELECT")
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = base
    bpy.ops.object.join()
    base.name = MESH
    base.data.name = MESH
    src_mat = base.material_slots[0].material if base.material_slots else None
    mat = src_mat.copy() if src_mat else bpy.data.materials.new("bodykun_skin")
    mat.name = "bodykun_skin"
    mat.use_backface_culling = True
    base.data.materials.clear()
    base.data.materials.append(mat)
    base.parent = ao
    mod = base.modifiers.new("Armature", "ARMATURE")
    mod.object = ao
    tris = sum(len(p.vertices) - 2 for p in base.data.polygons)
    print("rig: bones", len(ao.data.bones), "| verts", len(base.data.vertices),
          "| tris", tris, "| groups", len(base.vertex_groups),
          "| uv layers", len(base.data.uv_layers), "| materials", len(base.data.materials))


def stage_anim():
    scn = _scene()
    ao = load_rest()
    scn.render.fps = FPS
    scn.render.fps_base = 1.0
    for act in list(bpy.data.actions):
        bpy.data.actions.remove(act)

    idle_a = pose(hipz=ZA + 28.3, L=((0, 12), (15, 6)), R=((0, 12), (15, 6)),
                  chest=(-1.2, 0), head=(0, -4))
    idle_b = pose(hipz=ZA + 28.1, L=((0, 12), (15, 6)), R=((0, 12), (15, 6)),
                  chest=(1.2, 0), head=(0, 4))
    idle = keyed([(0.0, idle_a), (1.0, idle_b), (2.0, idle_a)])

    # Upright gaits (user decision): no lowered pelvis beyond ~0.12-0.14 m, shorter strides.
    # beta = 0.5 keeps both stance edges at phases 0 and 0.5, so the hip height
    # (min at the edges, max mid-stance) keeps the planted feet within leg reach.
    # Walk: stance speed = 2A/(beta*T) = 5.0 m/s exactly -> no sliding.
    # Run:  stance speed = 9.4 m/s against 10 m/s -> about 0.6 m/s (6 %) residual slide.
    walk = gait(T=0.4, beta=0.5, stride_m=2.0, lift=3.5,
                hip_fn=lambda p: ZA + 25.2 + 0.4 * (1 - math.cos(4 * math.pi * p)),
                arm_amp=25, flex=25, lean=2, twist=4)
    run = gait(T=0.25, beta=0.5, stride_m=2.35, lift=6.0,
               hip_fn=lambda p: ZA + 24.8 + 0.3 * (1 - math.cos(4 * math.pi * p)),
               arm_amp=50, flex=80, lean=8, twist=6)

    ready = pose(hipz=ZA + 28.3, L=((0, 12), (15, 6)), R=((0, 12), (15, 6)))
    crouch = pose(hipz=ZA + 20.0, L=((-35, 15), (-45, 15)), R=((-35, 15), (-45, 15)), chest=(6, 0))
    push = pose(hipz=ZA + 26.0, L=((165, 10), (170, 8)), R=((165, 10), (170, 8)), chest=(8, 0))
    tuck_a = pose(hipz=ZA + 25.5, ankR=(1.0, ZA + 9), ankL=(-1.0, ZA + 9),
                  L=((160, 10), (170, 8)), R=((160, 10), (170, 8)), chest=(8, 0))
    tuck_b = pose(hipz=ZA + 25.5, ankR=(1.0, ZA + 7), ankL=(-1.0, ZA + 7),
                  L=((150, 12), (160, 8)), R=((150, 12), (160, 8)), chest=(8, 0))
    jump = keyed([(0.0, ready), (0.12, crouch), (0.22, push), (0.36, tuck_a), (0.6, tuck_b)])

    def fall(t):
        w = math.sin(TAU * t)
        return pose(hipz=ZA + 25.5 + 0.4 * w,
                    ankR=(1.0 + 0.3 * w, ZA + 7 + 0.8 * w), ankL=(-1.0 - 0.3 * w, ZA + 7 - 0.8 * w),
                    L=((-5 + 4 * w, 40), (10 + 4 * w, 45)), R=((-5 - 4 * w, 40), (10 - 4 * w, 45)),
                    chest=(4, 0))
    land_a = fall(0.0)
    land_b = pose(hipz=ZA + 21.5, ankR=(1.0, ZA), ankL=(-1.0, ZA),
                  L=((-5, 40), (10, 45)), R=((-5, 40), (10, 45)), chest=(6, 0))
    land_c = pose(hipz=ZA + 22.5, L=((0, 12), (15, 6)), R=((0, 12), (15, 6)), chest=(3, 0))
    landing = keyed([(0.0, land_a), (0.08, land_b), (0.2, land_c), (0.35, ready)])

    atk = {"keys": [
        (0.0, pose(L=None, R=((0, 12), (15, 6)))),
        (0.22, pose(R=((-150, 10), (-175, 4)), spine=-2, chest=(-2, -25))),
        (0.36, pose(R=((80, -40), (90, -30)), spine=3, chest=(6, 35))),
        (0.5, pose(R=((70, -20), (80, -10)), spine=2, chest=(4, 20))),
        (0.8, pose(R=((0, 12), (15, 6)))),
    ]}
    attack = keyed(atk["keys"])

    def hold_fn(t):
        w = math.sin(math.pi * t)
        return pose(L=((55 + 2 * w, 8), (135 + 3 * w, 4)))
    hold = hold_fn
    light = keyed([(0.0, pose(L=((0, 12), (15, 6)))),
                   (0.35, pose(L=((20, 10), (110, 8)))),
                   (0.7, pose(L=((55, 8), (130, 4)))),
                   (1.0, pose(L=((55, 8), (135, 4))))])
    extinguish = keyed([(0.0, pose(L=((55, 8), (135, 4)))),
                        (0.4, pose(L=((20, 10), (110, 8)))),
                        (0.8, pose(L=((10, 12), (40, 8)))),
                        (1.0, pose(L=((0, 12), (15, 6))))])

    ERR["max_reach"] = 0.0
    ERR["clamped"] = 0
    clips = [
        ("idle", 120, idle, FULL_SET, True),
        ("walk", 30, walk, FULL_SET, True),
        ("run", 24, run, FULL_SET, True),
        ("jump", 36, jump, FULL_SET, True),
        ("fall", 60, fall, FULL_SET, True),
        ("land", 21, landing, FULL_SET, True),
        ("attack_right", 48, attack, ["Spine", "Chest", "UpperArm.R", "LowerArm.R", "Hand.R"], False),
        ("torch_light", 60, light, ["UpperArm.L", "LowerArm.L", "Hand.L"], False),
        ("torch_extinguish", 60, extinguish, ["UpperArm.L", "LowerArm.L", "Hand.L"], False),
        ("torch_hold_left", 120, hold, ["UpperArm.L", "LowerArm.L", "Hand.L"], False),
    ]
    for name, n, fn, keys, full in clips:
        ERR["max_reach"] = 0.0
        ERR["clamped"] = 0
        write_action(ao, name, n, fn, keys, full)
        print("clip", name, "frames", n, "sec", round(n / FPS, 3),
              "| max reach/limit", round(ERR["max_reach"], 4), "| clamped", ERR["clamped"])
    scn.frame_start = 0
    scn.frame_end = 120
    print("actions:", [a.name for a in bpy.data.actions])


def _bmesh_piece(bm, kind, dims, pos, mat_index):
    # Diff the mesh so this works whatever keys the bmesh op returns.
    v0, f0 = set(bm.verts), set(bm.faces)
    if kind == "cone":
        r1, r2, depth, seg = dims
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg,
                              radius1=r1, radius2=r2, depth=depth)
    elif kind == "box":
        bmesh.ops.create_cube(bm, size=1.0)
    else:  # sphere
        r, useg, vseg = dims
        bmesh.ops.create_uvsphere(bm, u_segments=useg, v_segments=vseg, radius=r)
    new_v = [v for v in bm.verts if v not in v0]
    new_f = [f for f in bm.faces if f not in f0]
    if kind == "box":
        for v in new_v:
            v.co.x *= dims[0]
            v.co.y *= dims[1]
            v.co.z *= dims[2]
    for v in new_v:
        v.co.x += pos[0]
        v.co.y += pos[1]
        v.co.z += pos[2]
    for f in new_f:
        f.material_index = mat_index


def _prop_material(name, rgba):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = 0.6
    return mat


def _prop_object(name, bm, mats):
    me = bpy.data.meshes.get(name) or bpy.data.meshes.new(name)
    bm.to_mesh(me)
    me.materials.clear()
    for m in mats:
        me.materials.append(m)
    bm.free()
    ob = bpy.data.objects.get(name)
    if ob is None:
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
    else:
        ob.data = me
    ob.location = (0, 0, 0)
    return ob


def stage_props():
    _scene()
    steel = _prop_material("bodykun_prop_steel", (0.62, 0.64, 0.68, 1.0))
    grip = _prop_material("bodykun_prop_grip", (0.30, 0.18, 0.10, 1.0))
    wood = _prop_material("bodykun_prop_wood", (0.35, 0.22, 0.12, 1.0))
    iron = _prop_material("bodykun_prop_iron", (0.22, 0.22, 0.24, 1.0))
    # sword: origin at grip centre, blade along +Z (Godot +Y after export)
    bm = bmesh.new()
    _bmesh_piece(bm, "cone", (0.8, 0.8, 4.5, 48), (0, 0, 0), 1)
    _bmesh_piece(bm, "sphere", (1.1, 24, 12), (0, 0, -2.6), 0)
    _bmesh_piece(bm, "box", (6.0, 1.2, 0.9), (0, 0, 2.7), 0)
    _bmesh_piece(bm, "box", (1.5, 0.3, 19.0), (0, 0, 12.65), 0)
    bm.faces.ensure_lookup_table()
    sword = _prop_object("bodykun_prop_sword", bm, [steel, grip])
    # torch: origin at handle centre, flame cup at top (+Z)
    bm = bmesh.new()
    _bmesh_piece(bm, "cone", (0.7, 0.7, 10.0, 72), (0, 0, 0), 0)
    _bmesh_piece(bm, "cone", (1.2, 1.8, 2.8, 72), (0, 0, 6.4), 1)
    torch = _prop_object("bodykun_prop_torch", bm, [wood, iron])
    for ob in (sword, torch):
        me = ob.data
        me.calc_loop_triangles()
        print("prop", ob.name, "tris", len(me.loop_triangles), "surfaces", len(me.materials))


def _export(path, objs, anim):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    kwargs = {"filepath": path, "export_format": "GLB", "use_selection": True,
              "export_yup": True, "export_apply": False, "export_skins": True,
              "export_all_influences": False, "export_materials": "EXPORT",
              "export_lights": False, "export_cameras": False, "export_extras": False,
              "export_animations": anim}
    if anim:
        kwargs["export_animation_mode"] = "ACTIONS"
    valid = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    dropped = [k for k in kwargs if k not in valid]
    kwargs = {k: v for k, v in kwargs.items() if k in valid}
    if dropped:
        print("export: not supported in this Blender, dropped", dropped)
    bpy.ops.export_scene.gltf(**kwargs)
    print("exported", path)


def stage_export():
    _scene()
    ao = bpy.data.objects[RIG]
    base = bpy.data.objects[MESH]
    ao.animation_data.action = bpy.data.actions["idle"]
    bpy.context.scene.frame_set(0)
    _export(OUT + "/bodykun_rigged.glb", [ao, base], True)
    _export(OUT + "/bodykun_prop_sword.glb", [bpy.data.objects["bodykun_prop_sword"]], False)
    _export(OUT + "/bodykun_prop_torch.glb", [bpy.data.objects["bodykun_prop_torch"]], False)
    blend = SRC + "/bodykun_rig.blend"
    datablocks = {ao, base, bpy.data.objects["bodykun_prop_sword"], bpy.data.objects["bodykun_prop_torch"]}
    datablocks |= set(bpy.data.actions)
    datablocks |= set(m for m in bpy.data.materials if m.name.startswith(("bodykun", "bodykun_prop")))
    datablocks |= set(bpy.data.meshes[n] for n in (MESH, "bodykun_prop_sword", "bodykun_prop_torch")
                      if n in bpy.data.meshes)
    datablocks |= {ao.data}
    bpy.data.libraries.write(blend, datablocks, fake_user=True)
    print("source saved", blend)


def run(stage):
    dispatch = {"rig": stage_rig, "anim": stage_anim, "props": stage_props, "export": stage_export}
    fn = dispatch[stage]
    fn()
