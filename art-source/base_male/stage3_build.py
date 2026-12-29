"""Stage 3 retopology + UV build for the base male (run inside Blender).

Needs the v5 blockout objects in the open session. Writes only new files.
H = one head = 0.45 m. Character faces +Y.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

H = 0.45
ROOT = "/var/home/ps5/Desktop/testing/art-source/base_male"
DST = ROOT + "/stage3_retopo_v3"
BLEND = ROOT + "/base_male_stage3_v2.blend"
SCENE = "BaseMale_Stage3_v3"
assert not os.path.exists(DST) and not os.path.exists(BLEND) and SCENE not in bpy.data.scenes

ref = bpy.data.objects["BaseMale_blockout_v5"].data
rb = bmesh.new(); rb.from_mesh(ref); TB = BVHTree.FromBMesh(rb); rb.free()

def ray(o, d):
    h = TB.ray_cast(Vector(o) * H, Vector(d).normalized())[0]
    return None if h is None else h / H

LEGCX = [(.10, .26), (.30, .258), (.55, .246), (.85, .236), (1.20, .224), (1.45, .206), (1.60, .184), (1.72, .17)]
def legcx(z):
    return float(np.interp(z, [t[0] for t in LEGCX], [t[1] for t in LEGCX]))

NAMES = ['torso', 'head', 'cap', 'leg', 'foot', 'sole', 'arm', 'handcap', 'earwall', 'earcap']
bm = bmesh.new()
lay = bm.faces.layers.int.new("island")
lock = {}

def V(p, **k):
    v = bm.verts.new(Vector(p) * H); lock[v] = k; return v

def F(vs, tag):
    f = bm.faces.new(vs); f[lay] = NAMES.index(tag); return f

def bridge(a, b, tag, closed):
    n = len(a)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        F((a[i], a[j], b[j], b[i]), tag)

def rayring(c, dirs, z_lock=None, x_lock=None):
    out = []
    for d in dirs:
        p = ray(c, d)
        if p is None:
            p = Vector(c) + Vector(d) * .15
        k = {}
        if z_lock is not None: k['z'] = z_lock
        if x_lock is not None: k['x'] = x_lock
        out.append(V(p, **k))
    return out

def grid(G, a, b, zfix=None):
    for i in range(1, a):
        for j in range(1, b):
            if (i, j) in G:
                continue
            u = i / a; v = j / b
            p = ((1-u)*G[(0, j)].co + u*G[(a, j)].co + (1-v)*G[(i, 0)].co + v*G[(i, b)].co
                 - ((1-u)*(1-v)*G[(0, 0)].co + u*(1-v)*G[(a, 0)].co + (1-u)*v*G[(0, b)].co + u*v*G[(a, b)].co))
            G[(i, j)] = V(p / H, **({'z': zfix} if zfix is not None else {}))
    return G

# ---- torso and neck (half, 16 segments front -> back)
NT = 16
tdirs = [(math.sin(math.pi*i/NT), math.cos(math.pi*i/NT), 0) for i in range(NT+1)]
trows = [1.62, 1.69, 1.76, 1.84, 1.885, 1.93, 1.975, 2.02, 2.065, 2.11, 2.155, 2.20, 2.245, 2.29, 2.335, 2.38, 2.425,
         2.47, 2.555, 2.635, 2.715, 2.785, 2.845, 2.888]
A0 = trows.index(2.47); A1 = A0 + 5; C0, C1 = 6, 11
T = []
for z in trows + [2.925, 2.96, 2.992]:
    r = rayring((0, 0 if z < 2.9 else -.035, z), tdirs, z_lock=z)
    for v in (r[0], r[-1]):
        v.co.x = 0; lock[v]['x'] = 0
    T.append(r)
for ri in range(len(T)-1):
    for c in range(NT):
        if A0 <= ri < A1 and C0 <= c < C1:
            continue
        F((T[ri][c], T[ri][c+1], T[ri+1][c+1], T[ri+1][c]), 'torso')

# ---- head: front columns are planar (x, z) so eye and mouth patches are rectangles
colx = [0, .043, .085, .128, .17, .213, .255]
hrows = [3.022, 3.045, 3.075, 3.105, 3.13, 3.1525, 3.195, 3.2375, 3.28, 3.3225, 3.365, 3.4075,
         3.465, 3.54, 3.625, 3.715, 3.80, 3.875]
HD = []
for z in hrows:
    W = ray((2, .12, z), (-1, 0, 0)); W = W.x if W and W.x > 0 else .12
    row = []
    for i, xc in enumerate(colx):
        x = xc
        if i > 3 and W*.92 < .255: x = .128 + (xc-.128)*max(.2, (W*.92-.128)/.127)
        if W < .16: x = xc*min(1, W*.9/.255)
        p = ray((x, 2, z), (0, -1, 0))
        k = {'z': z, 'face': x}
        if i == 0: k['x'] = 0
        row.append(V(p if p else (x, .3, z), **k))
    x6, y6 = row[6].co.x/H, row[6].co.y/H; yc = -.02
    a6 = math.atan2(x6, y6-yc)
    for i in range(7, NT+1):
        a = a6 + (math.pi-a6)*(i-6)/(NT-6)
        p = ray((0, yc, z), (math.sin(a), math.cos(a), 0))
        k = {'z': z}
        if i == NT: k['x'] = 0; p.x = 0
        if 3.14 < z < 3.47 and p.x > .36:  # keep the ear bulge out of the head skin
            p.x = min(p.x, float(np.interp(z, [3.12, 3.20, 3.28, 3.36, 3.47], [.335, .352, .364, .378, .392])))
            k['nofit'] = 1
        row.append(V(p, **k))
    HD.append(row)
mid = [V((T[-1][i].co + HD[0][i].co)/2/H, **({'x': 0} if i in (0, NT) else {})) for i in range(NT+1)]
bridge(T[-1], mid, 'head', False); bridge(mid, HD[0], 'head', False)
for a, b in zip(HD, HD[1:]):
    bridge(a, b, 'head', False)

# crown cap (quad grid)
top = HD[-1]; G = {}
for i in range(5): G[(i, 0)] = top[i]
for j in range(9): G[(4, j)] = top[4+j]
for i in range(5): G[(i, 8)] = top[16-i]
for j in range(1, 8):
    y = top[0].co.y/H + (top[16].co.y - top[0].co.y)/H*j/8
    p = ray((0, y, 6), (0, 0, -1)); G[(0, j)] = V((0, p.y, p.z), x=0)
G = grid(G, 4, 8)
for (i, j), v in G.items():
    if 0 < i < 4 and 0 < j < 8:
        p = ray((v.co.x/H, v.co.y/H, 6), (0, 0, -1))
        if p: v.co = p*H
for i in range(4):
    for j in range(8):
        F((G[(i, j)], G[(i+1, j)], G[(i+1, j+1)], G[(i, j+1)]), 'cap')

# ---- legs: 17 outer verts shared with the torso bottom + 9 crotch verts
ys = np.linspace(T[0][0].co.y/H, T[0][NT].co.y/H, 11)[1:-1]
crotch = []
for y in ys:
    p = ray((0, y, .5), (0, 0, 1)); crotch.append(V((0, y, p.z if p else 1.6), x=0))
ldirs = [math.radians(j*11.25 if j <= 16 else 180 + 18*(j-16)) for j in range(26)]
circ = [(math.sin(a), math.cos(a), 0) for a in ldirs]
rings = [T[0] + crotch[::-1]]
for z in [1.53, 1.48, 1.43, 1.38, 1.33, 1.28, 1.23, 1.18, 1.13, 1.08, 1.03, .99, .95, .90, .85, .80, .75, .70, .66,
          .61, .57, .52, .48, .44, .41, .36, .30, .24]:
    rings.append(rayring((legcx(z), 0, z), circ, z_lock=z))
for a, b in zip(rings, rings[1:]):
    bridge(a, b, 'leg', True)
prev = rings[-1]; foot_rings = [prev]
for z in (.21, .18, .12, .07, .03, 0.0):
    r = rayring((.262, .07, max(z, .012)), circ, z_lock=z); bridge(prev, r, 'foot', True); prev = r
    foot_rings.append(r)
L = prev; a, b = 4, 9; S = {}
for i in range(a+1): S[(i, 0)] = L[(i-2) % 26]
for j in range(b+1): S[(a, j)] = L[(2+j) % 26]
for i in range(a+1): S[(i, b)] = L[(2+b+(a-i)) % 26]
for j in range(b+1): S[(0, j)] = L[(2+b+a+(b-j)) % 26]
S = grid(S, a, b, zfix=0.0)
for i in range(a):
    for j in range(b):
        F((S[(i, j)], S[(i+1, j)], S[(i+1, j+1)], S[(i, j+1)]), 'sole')

# ---- arms: 5x5 opening in the torso side, 20-sided tube
loop = ([T[A1][c] for c in range(C0, C1+1)] + [T[r][C1] for r in range(A1-1, A0-1, -1)]
        + [T[A0][c] for c in range(C1-1, C0-1, -1)] + [T[r][C0] for r in range(A0+1, A1)])
assert len(loop) == 20
adirs = [(0, math.cos(math.radians(45+18*k)), math.sin(math.radians(45+18*k))) for k in range(20)]
for v, d in zip(loop, adirs):
    v.co = ray((.44, -.02, 2.66), d)*H; lock[v] = {'x': .44}
prev = loop; arm_rings = [loop]
for x in [.49, .545, .61, .69, .735, .78, .82, .86, .915, .965, 1.015, 1.07, 1.15, 1.19, 1.23, 1.31, 1.37, 1.41,
          1.445, 1.49, 1.535, 1.58, 1.63, 1.68, 1.72]:
    r = rayring((x, -.02, 2.66), adirs, x_lock=x); bridge(prev, r, 'arm', True); prev = r
    arm_rings.append(r)
L = prev; S = {}
for i in range(6): S[(i, 0)] = L[i]
for j in range(6): S[(5, j)] = L[5+j]
for i in range(6): S[(i, 5)] = L[15-i]
for j in range(6): S[(0, j)] = L[(20-j) % 20]
S = grid(S, 5, 5)
for (i, j), v in S.items():
    if 0 < i < 5 and 0 < j < 5:
        p = ray((3, v.co.y/H, v.co.z/H), (-1, 0, 0))
        if p: v.co = p*H
for i in range(5):
    for j in range(5):
        F((S[(i, j)], S[(i+1, j)], S[(i+1, j+1)], S[(i, j+1)]), 'handcap')

def seam_line(verts):
    for a_, b_ in zip(verts, verts[1:]):
        e = bm.edges.get((a_, b_))
        if e: e.seam = True
seam_line([r[NT] for r in T])                    # back of torso and neck
seam_line([T[-1][NT], mid[NT]] + [r[NT] for r in HD])  # back of head
seam_line([r[21] for r in rings[:]])             # inner leg (270 degrees)
seam_line([r[21] for r in foot_rings])           # inner foot
seam_line([r[12] for r in arm_rings])            # underside of arm and hand

loose = [v for v in bm.verts if not v.link_faces]
for v in loose: lock.pop(v, None)
bmesh.ops.delete(bm, geom=loose, context='VERTS')
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# ---- relax and fit to the v5 surface, keeping loops planar
def fit(v, p):
    k = lock.get(v, {})
    if 'face' in k:
        h = ray((k['face'], 2, k['z']), (0, -1, 0))
        return Vector((k['face'], h.y if h else p.y/H, k['z']))*H
    if 'nofit' not in k and k.get('z') != 0.0:
        h = TB.find_nearest(p)[0]
        if h: p = h.copy()
    if 'x' in k: p.x = k['x']*H
    if 'z' in k: p.z = k['z']*H
    return p

for it in range(6):
    new = {}
    for v in bm.verts:
        k = lock.get(v, {})
        if 'face' in k or 'nofit' in k:
            continue
        nb = [e.other_vert(v).co.copy() for e in v.link_edges]
        if k.get('x') == 0: nb += [Vector((-c.x, c.y, c.z)) for c in nb]
        new[v] = fit(v, v.co.lerp(sum(nb, Vector())/len(nb), .45))
    for v, p in new.items():
        v.co = p
for v in bm.verts:
    if 'face' not in lock.get(v, {}):
        v.co = fit(v, v.co.copy())

# ---- ears: extruded from the side of the head
def inear(f):
    c = f.calc_center_median()/H
    return f[lay] == NAMES.index('head') and c.x > .30 and ((c.y+.04)/.095)**2 + ((c.z-3.30)/.115)**2 < 1.0
cur = [f for f in bm.faces if inear(f)]
print("ear base faces", len(cur))
for f in cur: f[lay] = NAMES.index('earcap')
for dx, shr in [(.045, .93), (.028, .68)]:
    res = bmesh.ops.extrude_face_region(bm, geom=cur)
    newf = [g for g in res['geom'] if isinstance(g, bmesh.types.BMFace)]
    bmesh.ops.delete(bm, geom=[f for f in cur if f.is_valid and f not in newf], context='FACES')
    vs = {v for f in newf for v in f.verts}
    c = sum((v.co for v in vs), Vector())/len(vs)
    for v in vs:
        v.co.y = c.y + (v.co.y-c.y)*shr; v.co.z = c.z + (v.co.z-c.z)*shr; v.co.x += dx*H
    capset = set(newf)
    for f in newf:
        f[lay] = NAMES.index('earcap')
        for e in f.edges:
            for g in e.link_faces:
                if g not in capset: g[lay] = NAMES.index('earwall')
    cur = newf

zmin = min(v.co.z for v in bm.verts); zmax = max(v.co.z for v in bm.verts)
for v in bm.verts: v.co.z = (v.co.z-zmin)*1.8/(zmax-zmin)
bmesh.ops.mirror(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], axis='X', merge_dist=1e-5)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update()

# ---- surfaces: 0 body, 1 eyes (cut into the face), 2 mouth (overlay, hidden by default)
for f in bm.faces:
    c = f.calc_center_median()/H
    front = NAMES[f[lay]] == 'head' and c.y > .25
    f.material_index = 1 if front and .085 < abs(c.x) < .255 and 3.1525 < c.z < 3.41 else 0
    f.smooth = True
mouth = [f for f in bm.faces if NAMES[f[lay]] == 'head' and f.calc_center_median().y > .25*H
         and abs(f.calc_center_median().x) < .128*H and 3.045*H < f.calc_center_median().z < 3.13*H]
dup = bmesh.ops.duplicate(bm, geom=mouth)
mf = [g for g in dup['geom'] if isinstance(g, bmesh.types.BMFace)]
mv = [g for g in dup['geom'] if isinstance(g, bmesh.types.BMVert)]
bm.normal_update()
for v in mv: v.co += v.normal*0.0012
for f in mf: f.material_index = 2
bm.normal_update()

# ---- UVs (pixel coordinates, origin top-left): seam-based unwrap, then fixed layout
me = bpy.data.meshes.new("BaseMale_body_v3"); bm.to_mesh(me); bm.free()
me.uv_layers.new(name="UVMap")
sc = bpy.data.scenes.new(SCENE); bpy.context.window.scene = sc
ob = bpy.data.objects.new("BaseMale_body_v3", me); sc.collection.objects.link(ob)

def mat(name, col, alpha=1):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Alpha"].default_value = alpha
    m.diffuse_color = (*col, alpha); return m
for n, al in (("BM_body", 1), ("BM_eyes", 1), ("BM_mouth", 0.0)):
    me.materials.append(mat(n, (.55, .33, .23), al))
me.materials[2]["hidden_by_default"] = True
sc["closed_eye_lid_colour_srgb"] = "#55251a"
sc["blink_uv_offset_godot"] = [0.0, 416/2048]

bpy.context.view_layer.objects.active = ob; ob.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_mode(type='FACE')
bm = bmesh.from_edit_mesh(me); bm.normal_update()
lay = bm.faces.layers.int["island"]
def key_of(f):
    t = NAMES[f[lay]]
    return (t, 0 if t in ('torso', 'head', 'cap') else (1 if f.calc_center_median().x > 0 else -1))
ear_edges = {}
for e in bm.edges:
    fs = [f for f in e.link_faces if f.material_index != 2]
    if len(fs) == 2 and key_of(fs[0]) != key_of(fs[1]):
        e.seam = True
    if len(fs) == 2 and all(NAMES[f[lay]] == 'earwall' for f in fs):
        d = e.verts[1].co - e.verts[0].co
        if abs(d.x) > max(abs(d.y), abs(d.z)):
            m = (e.verts[0].co + e.verts[1].co)/2/H
            ang = abs(math.atan2(m.y+.04, m.z-3.30))
            k = (m.x > 0, abs(m.x) > .43)
            if k not in ear_edges or ang > ear_edges[k][0]:
                ear_edges[k] = (ang, e)
for _, e in ear_edges.values():
    e.seam = True
for f in bm.faces:
    f.select_set(False)
for f in bm.faces:
    if f.material_index == 0:
        f.select_set(True)
bmesh.update_edit_mesh(me)
bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.002)
bm = bmesh.from_edit_mesh(me)
lay = bm.faces.layers.int["island"]; uvl = bm.loops.layers.uv.active

islands, eye_uv, mouth_uv = {}, [], []
for f in bm.faces:
    if f.material_index == 1:
        eye_uv.append((f, 1 if f.calc_center_median().x > 0 else -1))
    elif f.material_index == 2:
        mouth_uv.append(f)
    else:
        islands.setdefault(key_of(f), []).append((f, [tuple(l[uvl].uv) for l in f.loops]))

def area(poly):
    return .5*sum(poly[i][0]*poly[(i+1) % len(poly)][1] - poly[(i+1) % len(poly)][0]*poly[i][1] for i in range(len(poly)))

for key, faces in islands.items():
    t, side = key
    signed = sum(area(uv) for _, uv in faces)
    if signed < 0:
        faces = [(f, [(-u, v) for u, v in uv]) for f, uv in faces]
    # same texel scale everywhere: match UV area to 3D area (H units)
    k = math.sqrt(sum(f.calc_area() for f, _ in faces)/abs(signed))/H
    # rotate so the island's "up" direction points up in the texture
    grad = np.zeros(2)
    for f, uv in faces:
        A = np.array([[uv[i][0]-uv[0][0], uv[i][1]-uv[0][1]] for i in (1, 2, 3)])
        def h(co):
            if t in ('arm', 'earwall'): return abs(co.x)
            if t in ('cap', 'sole'): return co.y
            return co.z
        dh = np.array([h(f.verts[i].co) - h(f.verts[0].co) for i in (1, 2, 3)])
        g = np.linalg.lstsq(A, dh, rcond=None)[0]
        n = np.linalg.norm(g)
        if n > 1e-9: grad += g/n*f.calc_area()
    th = math.pi/2 - math.atan2(grad[1], grad[0])
    c_, s_ = math.cos(th), math.sin(th)
    islands[key] = [(f, [((c_*u - s_*v)*k, (s_*u + c_*v)*k) for u, v in uv]) for f, uv in faces]

def setuv(loop, px, py):
    loop[uvl].uv = (px/2048, 1 - py/2048)

def pack(keys, x0, y0, x1, y1, pad=8):
    boxes = {}
    for k in keys:
        pts = [p for _, uv in islands[k] for p in uv]
        u0 = min(p[0] for p in pts); v0 = min(p[1] for p in pts)
        boxes[k] = (u0, v0, max(p[0] for p in pts)-u0, max(p[1] for p in pts)-v0)
    def attempt(s):
        items = []
        for k in keys:
            w, h = boxes[k][2]*s + pad, boxes[k][3]*s + pad
            rot = h > w  # lay islands landscape
            items.append((k, h if rot else w, w if rot else h, rot))
        items.sort(key=lambda i: -i[2])
        shelves, out, used = [], {}, 0
        for k, w, h, rot in items:
            for sh in shelves:
                if sh[1] + w <= x1-x0 and h <= sh[2]:
                    out[k] = (x0+sh[1], y0+sh[0], rot); sh[1] += w; break
            else:
                if w > x1-x0 or used + h > y1-y0:
                    return None
                out[k] = (x0, y0+used, rot); shelves.append([used, w, h]); used += h
        return out
    lo, hi = 1.0, 6000.0
    for _ in range(40):
        m = (lo+hi)/2
        if attempt(m): lo = m
        else: hi = m
    s = lo; placed = attempt(s)
    for k in keys:
        u0, v0, du, dv = boxes[k]; px, py, rot = placed[k]
        for f, uv in islands[k]:
            for l, (u, v) in zip(f.loops, uv):
                a, b = (u-u0)*s, (v-v0)*s
                if rot:  # 90 degree rotation, winding preserved
                    a, b = dv*s - b, a
                    setuv(l, px+pad/2+a, py+pad/2+(du*s-b))
                else:
                    setuv(l, px+pad/2+a, py+pad/2+(dv*s-b))
    print("pack region", (x0, y0, x1, y1), "texel density %.0f px/m" % (s/H))

pack([k for k in islands if k[0] in ('torso', 'leg', 'foot', 'sole', 'arm', 'handcap')], 16, 1040, 2032, 2032)
pack([k for k in islands if k[0] in ('head', 'cap')], 592, 16, 2032, 1008)
pack([k for k in islands if k[0] in ('earwall', 'earcap')], 16, 848, 288, 1008, pad=6)

EYE_PX = {-1: (16, 16), 1: (304, 16)}   # top-left of the open island; -1 = character's left
for f, s in eye_uv:
    ox, oy = EYE_PX[s]
    for l in f.loops:
        x, z = l.vert.co.x/H, l.vert.co.z/H
        inner, outer = .085, .255
        # image left-to-right as seen from the front = decreasing world x
        x_left = outer if s > 0 else -inner
        setuv(l, ox + (x_left - x)/(outer-inner)*256, oy + (3.41 - z)/(3.41-3.1525)*384)
pts = [l.vert.co/H for f in mouth_uv for l in f.loops]
mx = max(p.x for p in pts); mz0 = min(p.z for p in pts); mz1 = max(p.z for p in pts)
ms = 240/(2*mx)
for f in mouth_uv:
    for l in f.loops:
        p = l.vert.co/H
        setuv(l, 432 - p.x*ms, 928 - (p.z - (mz0+mz1)/2)*ms)
print("mouth bounds H: x +-%.3f z %.3f..%.3f, y %.3f..%.3f" % (mx, mz0, mz1, min(p.y for p in pts), max(p.y for p in pts)))

bmesh.update_edit_mesh(me)
bpy.ops.object.mode_set(mode='OBJECT')

# ---- checks
bm = bmesh.new(); bm.from_mesh(me)
quads = sum(len(f.verts) == 4 for f in bm.faces)
print("faces", len(bm.faces), "quads", quads, "tris", sum(len(f.verts)-2 for f in bm.faces), "verts", len(bm.verts),
      "surfaces", len(me.materials))
for i in range(3):
    print(" surface", i, "tris", sum(len(f.verts)-2 for f in bm.faces if f.material_index == i))
print("body+eye non-manifold edges",
      sum(not e.is_manifold for e in bm.edges if any(f.material_index != 2 for f in e.link_faces)))
d = [TB.find_nearest(v.co)[3] for v in bm.verts]
nb = BVHTree.FromBMesh(bm); d2 = [nb.find_nearest(v.co)[3] for v in ref.vertices]
print("deviation mm: new->v5 mean %.1f p99 %.1f max %.1f | v5->new mean %.1f p99 %.1f max %.1f" % (
    np.mean(d)*1000, np.percentile(d, 99)*1000, max(d)*1000, np.mean(d2)*1000, np.percentile(d2, 99)*1000, max(d2)*1000))
body = BVHTree.FromBMesh(bm); bm.free()
co = [v.co/H for v in me.vertices]
def hit(o, dr): return body.ray_cast(Vector(o)*H, Vector(dr))[0]
o = hit((3, 0, 1.2), (-1, 0, 0)).x/H; i = hit((0, 0, 1.2), (1, 0, 0)).x/H
hv = [c for c in co if c.x > 1.45 and c.z > 2.2]; fv = [c for c in co if c.z < .14 and c.x > 0]
print("thigh w %.3f hips %.3f hand w %.3f len %.3f foot w %.3f len %.3f span %.3f height %.4f" % (
    o-i, 2*hit((.7, -.02, 1.70), (-1, 0, 0)).x/H, max(c.y for c in hv)-min(c.y for c in hv), max(c.x for c in co)-1.41,
    max(c.x for c in fv)-min(c.x for c in fv), max(c.y for c in fv)-min(c.y for c in fv),
    2*max(c.x for c in co), max(v.co.z for v in me.vertices)))

# UV overlap (pixel centres covered more than once) and layout image
uvd = me.uv_layers["UVMap"].data
cover = np.zeros((2048, 2048), dtype=np.uint16)
layout = np.zeros((2048, 2048, 4), dtype=np.float32); layout[...] = (.12, .12, .13, 1)
fill = [(.45, .33, .27, 1), (.20, .35, .65, 1), (.65, .12, .10, 1)]
allpts = []
for p in me.polygons:
    q = [(uvd[li].uv.x*2048, (1-uvd[li].uv.y)*2048) for li in p.loop_indices]
    allpts += q
    for tri in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
        xs = [t[0] for t in tri]; ysx = [t[1] for t in tri]
        x0, x1 = max(0, int(min(xs))), min(2048, int(max(xs))+2)
        y0, y1 = max(0, int(min(ysx))), min(2048, int(max(ysx))+2)
        gx, gy = np.meshgrid(np.arange(x0, x1)+.5137, np.arange(y0, y1)+.5071)
        w = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            w.append((tri[b][0]-tri[a][0])*(gy-tri[a][1]) - (tri[b][1]-tri[a][1])*(gx-tri[a][0]))
        inside = ((w[0] > 0) & (w[1] > 0) & (w[2] > 0)) | ((w[0] < 0) & (w[1] < 0) & (w[2] < 0))
        cover[y0:y1, x0:x1] += inside
        layout[y0:y1, x0:x1][inside] = fill[p.material_index]
    for k in range(4):
        a = np.array(q[k]); b = np.array(q[(k+1) % 4]); n = int(np.abs(b-a).max())+1
        pts = (a + (b-a)*np.linspace(0, 1, n)[:, None]).astype(int).clip(0, 2047)
        layout[pts[:, 1], pts[:, 0]] = (.92, .92, .9, 1)
for ox in (16, 304):  # reserved closed-eye islands (no geometry)
    for yy in (432, 815): layout[yy:yy+2, ox:ox+256] = (1, .75, .2, 1)
    for xx in (ox, ox+254): layout[432:816, xx:xx+2] = (1, .75, .2, 1)
print("UV range px x %.0f..%.0f y %.0f..%.0f" % (min(a for a, _ in allpts), max(a for a, _ in allpts),
      min(b for _, b in allpts), max(b for _, b in allpts)), "overlapping px", int((cover > 1).sum()),
      "covered %.0f%%" % (100*(cover > 0).mean()))

os.makedirs(DST, exist_ok=False)
def save_png(arr, name):
    h, w = arr.shape[:2]
    im = bpy.data.images.new("BM3_tmp", w, h, alpha=True)
    im.pixels.foreach_set(np.ascontiguousarray(arr, dtype=np.float32).ravel())
    im.filepath_raw = f"{DST}/{name}.png"; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)
save_png(layout[::-1], "uv_layout")

# ---- preview copies (vertex colours only; no textures authored)
def preview(name, tint, with_mouth):
    m = me.copy(); m.name = name
    col = m.color_attributes.new("preview", 'BYTE_COLOR', 'CORNER')
    for p in m.polygons:
        z = p.center.z/H
        c = (.06, .06, .065) if (1.33 < z < 1.93 and abs(p.center.x) < .55*H) else (.55, .33, .23)
        if tint and p.material_index == 1: c = (.20, .32, .55)
        if tint and p.material_index == 2: c = (.6, .08, .06)
        for li in p.loop_indices: col.data[li].color = (*c, 1)
    m.color_attributes.active_color = m.color_attributes["preview"]
    if not with_mouth:
        b = bmesh.new(); b.from_mesh(m)
        bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index == 2], context='FACES')
        b.to_mesh(m); b.free()
    o = bpy.data.objects.new(name, m); sc.collection.objects.link(o); return o

default = preview("BM3_preview_default", False, False)
tinted = preview("BM3_preview_surfaces", True, True)
wire = preview("BM3_preview_wire", False, True)
for d_ in wire.data.color_attributes["preview"].data: d_.color = (.01, .01, .01, 1)
md = wire.modifiers.new("w", 'WIREFRAME'); md.thickness = .0016; md.use_replace = True; md.use_even_offset = False
# eye placeholders: same size and position as v5, preview only
e = bpy.data.objects["BaseMale_eyes_v5"].data.copy(); e.name = "BM3_eye_placeholders"
for v in e.vertices:
    v.co.y = body.ray_cast(Vector((v.co.x, 1, v.co.z)), Vector((0, -1, 0)))[0].y + .0025
col = e.color_attributes.new("preview", 'BYTE_COLOR', 'CORNER')
for dd in col.data: dd.color = (.008, .006, .008, 1)
e.color_attributes.active_color = col
eyes = bpy.data.objects.new("BM3_eye_placeholders", e); sc.collection.objects.link(eyes)
ob.hide_render = True; ob.hide_viewport = True

old = bpy.data.scenes["BaseMale_Blockout"]
sc.render.engine = old.render.engine
sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'VERTEX'; sh.show_specular_highlight = False
sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = 1024
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
VIEWS = ["front_ortho", "front", "side", "back", "three_quarter"]
for nm in VIEWS: sc.collection.objects.link(old.collection.objects["BM_cam_"+nm])
face_cam = bpy.data.cameras.new("BM3_cam_face"); face_cam.type = 'ORTHO'; face_cam.ortho_scale = .55
face = bpy.data.objects.new("BM3_cam_face", face_cam); sc.collection.objects.link(face)
face.location = (0, 5, 3.4*H); face.rotation_euler = Vector((0, -1, 0)).to_track_quat('-Z', 'Y').to_euler()

def render(cam, visible, name):
    for o_ in (default, tinted, wire, eyes):
        o_.hide_render = o_ not in visible; o_.hide_viewport = o_.hide_render
    sc.camera = cam; q = f"{DST}/{name}.png"; sc.render.filepath = q
    bpy.ops.render.render(write_still=True, scene=sc.name)
    im = bpy.data.images.load(q, check_existing=False)
    a = np.empty(1024*1024*4, dtype=np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return a.reshape(1024, 1024, 4).copy()

c = lambda n: sc.collection.objects["BM_cam_"+n]
dflt = {n: render(c(n), (default, eyes), "default_"+n) for n in VIEWS}
wires = [render(c(n), (tinted, wire), "wire_"+n) for n in ("front_ortho", "side", "back", "three_quarter")]
faces = [render(face, (default,), "face_default_no_placeholders"), render(face, (tinted, wire), "face_surfaces")]
blank = np.zeros((1024, 1024, 4), dtype=np.float32)
save_png(np.vstack([np.hstack([dflt["back"], dflt["three_quarter"], blank]),
                    np.hstack([dflt["front_ortho"], dflt["front"], dflt["side"]])]), "sheet_default")
save_png(np.vstack([np.hstack(wires[2:]+[faces[0]]), np.hstack(wires[:2]+[faces[1]])]), "sheet_wire")
for o_ in (tinted, wire): o_.hide_render = True; o_.hide_viewport = True
default.hide_render = False; default.hide_viewport = False; eyes.hide_render = False; eyes.hide_viewport = False
sc.camera = c("front_ortho")
bpy.ops.wm.save_as_mainfile(filepath=BLEND, copy=True)
print("saved", BLEND, os.path.getsize(BLEND))
