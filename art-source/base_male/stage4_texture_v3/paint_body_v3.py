"""Paint the body (skin, shorts) over a copy of the v2 albedo, then render. Run inside Blender.
Only rows >= 1032 (body islands) are repainted; head, ears, eyes and mouth are copied from v2.
Geometry and UVs are never edited. H = 0.45 m. Character faces +Y.
"""
import bpy, bmesh, math, random
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

H = 0.45
ROOT = "/var/home/ps5/Desktop/testing/art-source/base_male"
OUT = ROOT + "/stage4_texture_v3"
V2 = ROOT + "/stage3_texture_v2/base_male_albedo_v2.png"
SRC = bpy.data.scenes["BaseMale_Stage3_v3"].collection.objects["BaseMale_body_v3"].data

def hexc(h):
    return np.array([int(h[i:i+2], 16) for i in (1, 3, 5)], dtype=np.float32) / 255
SKIN, LIGHT, SH1, SH2 = hexc("#c49b84"), hexc("#cda58e"), hexc("#b58a75"), hexc("#a47866")
CLOTH, C_LIGHT, C_SH1, C_SH2 = hexc("#454548"), hexc("#515156"), hexc("#3a3a3e"), hexc("#2f2f33")

# ---- per-vertex ambient occlusion (direction independent: no baked light, no ground)
bm = bmesh.new(); bm.from_mesh(SRC); bm.normal_update(); bm.verts.ensure_lookup_table()
tree = BVHTree.FromBMesh(bm)
rng = random.Random(7)
dirs = []
while len(dirs) < 160:
    d = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
    if .1 < d.length <= 1:
        dirs.append(d.normalized())
ao = np.zeros(len(bm.verts), dtype=np.float32)
nor = np.array([v.normal for v in bm.verts], dtype=np.float32)
for v in bm.verts:
    n = v.normal; o = v.co + n*.004; acc = tot = 0.0
    for d in dirs:
        w = d.dot(n)
        if w <= .05:
            continue
        hit = tree.ray_cast(o, d, .6*H)
        tot += w
        if hit[0] is not None:
            acc += w*(1 - hit[3]/(.6*H))
    ao[v.index] = acc/max(tot, 1e-6)
nb = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
for _ in range(3):
    ao = np.array([(ao[i] + ao[nb[i]].mean())/2 if nb[i] else ao[i] for i in range(len(ao))], dtype=np.float32)
bm.free()

# ---- bake position, normal y and AO of the body islands into UV space (2x supersampled)
S, TOP = 4096, 2048           # TOP: first supersampled row that may be repainted region starts below
pos = np.zeros((S, S, 3), dtype=np.float32)
ny = np.zeros((S, S), dtype=np.float32)
occ = np.zeros((S, S), dtype=np.float32)
cov = np.zeros((S, S), dtype=bool)
island = np.array([d.value for d in SRC.attributes["island"].data])
uvd = SRC.uv_layers.active.data
SRC.calc_loop_triangles()
for tri in SRC.loop_triangles:
    if island[tri.polygon_index] not in (0, 3, 4, 5, 6, 7):
        continue
    q = np.array([(uvd[l].uv.x*S, (1-uvd[l].uv.y)*S) for l in tri.loops])
    ids = list(tri.vertices)
    P = np.array([SRC.vertices[v].co for v in ids], dtype=np.float32) / H
    x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
    x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 1, S)
    gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
    d = (q[1, 1]-q[2, 1])*(q[0, 0]-q[2, 0]) + (q[2, 0]-q[1, 0])*(q[0, 1]-q[2, 1])
    if abs(d) < 1e-9:
        continue
    a = ((q[1, 1]-q[2, 1])*(gx-q[2, 0]) + (q[2, 0]-q[1, 0])*(gy-q[2, 1])) / d
    b = ((q[2, 1]-q[0, 1])*(gx-q[2, 0]) + (q[0, 0]-q[2, 0])*(gy-q[2, 1])) / d
    c = 1 - a - b
    ins = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6)
    sl = (slice(y0, y1), slice(x0, x1))
    pos[sl][ins] = (a[..., None]*P[0] + b[..., None]*P[1] + c[..., None]*P[2])[ins]
    ny[sl][ins] = (a*nor[ids[0], 1] + b*nor[ids[1], 1] + c*nor[ids[2], 1])[ins]
    occ[sl][ins] = (a*ao[ids[0]] + b*ao[ids[1]] + c*ao[ids[2]])[ins]
    cov[sl][ins] = True
assert cov.any() and not cov[:2064].any()

# ---- paint
p = pos[cov]
x, y, z = p[:, 0], p[:, 1], p[:, 2]
ax = np.abs(x); n_y = ny[cov]; o = occ[cov]
front = np.clip((n_y - .15)/.35, 0, 1); back = np.clip((-n_y - .15)/.35, 0, 1)

def smooth(a, b, v):
    t = np.clip((v - a)/(b - a), 0, 1)
    return t*t*(3 - 2*t)

def stroke(u, v, pts, width, weight):
    """Coverage of a tapered brush stroke through pts = [(u, v), ...]."""
    best = np.full(u.shape, 9.0, dtype=np.float32)
    if len(pts) > 2:                      # smooth curve through the control points
        P = [np.array(q, float) for q in pts]
        P = [2*P[0]-P[1]] + P + [2*P[-1]-P[-2]]
        curve = []
        for a0, a1, a2, a3 in zip(P, P[1:], P[2:], P[3:]):
            for k in range(8):
                m = k/8
                curve.append(.5*(2*a1 + (a2-a0)*m + (2*a0-5*a1+4*a2-a3)*m*m + (3*a1-a0-3*a2+a3)*m**3))
        pts = curve + [P[-2]]
    n = len(pts) - 1
    for i, ((u0, v0), (u1, v1)) in enumerate(zip(pts, pts[1:])):
        du, dv = u1-u0, v1-v0
        t = np.clip(((u-u0)*du + (v-v0)*dv)/(du*du + dv*dv), 0, 1)
        along = (i + t)/n
        half = width*(.35 + .65*np.sin(np.pi*np.clip(along, .04, .96))**.6)/2
        best = np.minimum(best, np.hypot(u-u0-t*du, v-v0-t*dv) - half)
    return (1 - smooth(-.004, .006, best))*weight

def blob(u, v, cu, cv, ru, rv):
    return 1 - smooth(.85, 1.1, np.hypot((u-cu)/ru, (v-cv)/rv))

def layer(col, mask, colour):
    return col + (colour - col)*mask[:, None]

# slight brush wobble so band edges do not look mechanical
wob = (np.sin(23*x + 11*z) * np.sin(17*z - 13*y) + .5*np.sin(41*y + 37*x)).astype(np.float32)

shorts = (z > 1.33) & (z < 1.93) & (ax < .55)
skin = ~shorts
neck = 1 - smooth(2.66, 2.92, z)        # 0 at the neck join so it matches the flat head skin
col = np.tile(SKIN, (len(x), 1))

# occlusion bands
ov = o + .003*wob
col = layer(col, smooth(.17, .20, ov)*neck, SH1)
col = layer(col, smooth(.42, .46, ov)*neck, SH2)

# raised forms (symmetric, not a light direction): wide and faint
col = layer(col, .35*(1 - smooth(.45, 1.15, np.hypot((ax-.16)/.15, (z-2.56)/.11)))*front, LIGHT)   # chest
col = layer(col, .45*(1 - smooth(.45, 1.15, np.hypot((ax-.205)/.07, (z-.90)/.08)))*front, LIGHT)   # knee caps

# drawn anatomy, one shadow tone
s = np.zeros(len(x), dtype=np.float32)
def add(m):
    global s
    s = np.maximum(s, m)
add(stroke(ax, z, [(.045, 2.435), (.13, 2.40), (.22, 2.42), (.29, 2.49)], .022, .85)*front)  # under chest
add(stroke(ax, z, [(.0, 2.33), (.0, 2.22), (.0, 2.13)], .012, .65)*front)                     # midline
add(stroke(ax, z, [(.05, 2.755), (.13, 2.74), (.23, 2.765)], .014, .6)*front)                 # collarbones
add(stroke(ax, z, [(.0, 2.68), (.0, 2.40), (.0, 2.06)], .016, .75)*back)                      # spine
add(stroke(ax, z, [(.08, 2.52), (.13, 2.41), (.23, 2.41)], .016, .6)*back)                    # blade edge
add(stroke(ax, z, [(.155, .80), (.205, .782), (.255, .80)], .018, .7)*front)                  # under knee cap
add(stroke(ax, z, [(.15, .875), (.21, .862), (.27, .88)], .018, .7)*back)                     # knee crease
col = layer(col, s*neck*skin, SH1)
col = layer(col, blob(x, z, 0, 2.055, .016, .028)*front, SH2)                                  # navel

# shorts
cl = np.tile(CLOTH, (len(x), 1))
cl = layer(cl, smooth(.22, .27, ov), C_SH1)
waist = smooth(1.826, 1.832, z)
cl = layer(cl, waist, C_LIGHT)
cl = layer(cl, (1 - smooth(.008, .012, np.abs(z - 1.822))), C_SH2)           # waistband seam
cl = layer(cl, (1 - smooth(.006, .010, np.abs(z - 1.375))), C_SH1)           # leg hem seam
seam = np.zeros(len(x), dtype=np.float32)
seam = np.maximum(seam, stroke(ax, z, [(.0, 1.50), (.0, 1.66), (.0, 1.80)], .016, 1.0)*np.maximum(front, back))
seam = np.maximum(seam, stroke(ax, z, [(.02, 1.495), (.10, 1.555), (.21, 1.69)], .022, .9)*front)   # groin folds
seam = np.maximum(seam, stroke(ax, z, [(.035, 1.50), (.14, 1.46), (.26, 1.505)], .022, .9)*back)     # seat folds
cl = layer(cl, seam, C_SH2)
hl = np.maximum(stroke(ax, z, [(.04, 1.54), (.11, 1.60), (.19, 1.71)], .020, .8)*front,
                stroke(ax, z, [(.05, 1.53), (.14, 1.495), (.24, 1.535)], .024, .8)*back)
cl = layer(cl, hl, C_LIGHT)
col = np.where(shorts[:, None], cl, col)
# faint painterly tone variation, off at the neck join
col = col * (1 + .003*wob*neck)[:, None]

img = np.zeros((S, S, 3), dtype=np.float32)
img[cov] = np.clip(col, 0, 1)
c2 = cov.reshape(2048, 2, 2048, 2).astype(np.float32)
n = c2.sum((1, 3))
new = (img.reshape(2048, 2, 2048, 2, 3)*c2[..., None]).sum((1, 3)) / np.maximum(n, 1)[..., None]
have = n > 0
for _ in range(8):
    acc = np.zeros_like(new); cnt = np.zeros(have.shape, dtype=np.float32)
    for axis, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
        hv = np.roll(have, sh, axis)
        acc += np.roll(new, sh, axis)*hv[..., None]; cnt += hv
    grow = (~have) & (cnt > 0)
    new[grow] = acc[grow]/cnt[grow][:, None]; have |= grow

def load_rgba(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w*h*4, dtype=np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1].copy()

def save_rgba(top_down, path):
    h, w = top_down.shape[:2]
    im = bpy.data.images.new("T3_tmp", w, h, alpha=True)
    im.pixels.foreach_set(np.ascontiguousarray(top_down[::-1], dtype=np.float32).ravel())
    im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)

old = load_rgba(V2)
alb = old.copy()
region = have.copy(); region[:1032] = False
alb[..., :3][region] = new[region]
TEX = OUT + "/base_male_albedo_v3.png"
save_rgba(alb, TEX)

# ---- temporary preview scene, removed afterwards
before = bpy.context.window.scene
sc = bpy.data.scenes.new("TMP_T3"); bpy.context.window.scene = sc
sc.render.engine = bpy.data.scenes["BaseMale_Stage3_v3"].render.engine
sh = sc.display.shading; sh.light = 'FLAT'; sh.color_type = 'TEXTURE'; sh.show_specular_highlight = False
sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
image = bpy.data.images.load(TEX)
mat = bpy.data.materials.new("TMP_T3_mat"); mat.use_nodes = True
nt = mat.node_tree
node = nt.nodes.new("ShaderNodeTexImage"); node.image = image
nt.links.new(node.outputs["Color"], next(k for k in nt.nodes if k.type == "BSDF_PRINCIPLED").inputs["Base Color"])
nt.nodes.active = node
me = SRC.copy()
for i in range(len(me.materials)):
    me.materials[i] = mat
b = bmesh.new(); b.from_mesh(me)
bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index == 2], context='FACES')
b.to_mesh(me); b.free()
ob = bpy.data.objects.new("TMP_T3_body", me); sc.collection.objects.link(ob)
cams = []

def render(name, direction, height, px, scale):
    cam = bpy.data.cameras.new("TMP_T3_" + name); cam.type = 'ORTHO'; cam.ortho_scale = scale
    c = bpy.data.objects.new(cam.name, cam); sc.collection.objects.link(c); cams.append(c)
    d = Vector(direction).normalized()
    c.location = Vector((0, 0, height)) + d*5
    c.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc.camera = c
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.render.filepath = f"{OUT}/{name}.png"
    bpy.ops.render.render(write_still=True, scene=sc.name)
    return load_rgba(sc.render.filepath)

DIRS = {"front": (0, 1, 0), "three_quarter": (.7, .75, .18), "side": (1, 0, 0), "back": (0, -1, 0)}
views = [render(n, d, .9, 1024, 1.95) for n, d in DIRS.items()]
head = render("head", (0, 1, 0), 3.5*H, 1024, .56)
small = render("small", (0, 1, 0), .9, 440, H*440/100)
pad = np.zeros((1024, 1024, 4), dtype=np.float32); pad[292:732, 292:732] = small
save_rgba(np.vstack([np.hstack(views), np.hstack([head, pad, np.zeros((1024, 2048, 4), dtype=np.float32)])]),
          OUT + "/sheet.png")

for c in cams:
    cd = c.data; bpy.data.objects.remove(c); bpy.data.cameras.remove(cd)
bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); bpy.data.materials.remove(mat)
bpy.data.images.remove(image)
bpy.context.window.scene = before; bpy.data.scenes.remove(sc)

t = load_rgba(TEX)
print("rows <1032 identical to v2:", bool(np.array_equal(t[:1032], old[:1032])),
      "| changed pixels:", int((np.abs(t - old).max(2) > .001).sum()))
