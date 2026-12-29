"""Final eye variant V2 albedo on the approved v3 UVs, plus renders and measurements. Run inside Blender.
Geometry and UVs are never edited. H = one head = 0.45 m. Character faces +Y.
Skin and shorts are flat fills.
"""
import bpy, bmesh, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

H = 0.45
OUT = "/var/home/ps5/Desktop/testing/art-source/base_male/stage3_texture_v2"
assert not any(f.endswith((".png", ".blend")) for f in os.listdir(OUT))
assert "BaseMale_Textured_v2" not in bpy.data.scenes
SRC = bpy.data.scenes["BaseMale_Stage3_v3"].collection.objects["BaseMale_body_v3"].data

def hexc(h):
    return np.array([int(h[i:i+2], 16) for i in (1, 3, 5)], dtype=np.float32) / 255
SKIN, SHORTS = hexc("#c49b84"), hexc("#454548")
BLACK, RIM, GLINT = hexc("#000000"), hexc("#55251a"), hexc("#80a387")

EZ, W, HT, SPACING, GLINT_D = 3.28, .11, .20, .34, .028
RIM_T, BROW_T, BROW_GAP, LID_T = .011, .018, .045, .022
OFFSET = 416

# ---- bake 3D position and surface id into UV space (2x supersampled)
S = 4096
pos = np.zeros((S, S, 3), dtype=np.float32)
surf = np.full((S, S), -1, dtype=np.int8)
uvd = SRC.uv_layers.active.data
SRC.calc_loop_triangles()
for tri in SRC.loop_triangles:
    q = np.array([(uvd[l].uv.x*S, (1-uvd[l].uv.y)*S) for l in tri.loops])
    P = np.array([SRC.vertices[v].co for v in tri.vertices], dtype=np.float32) / H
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
    pos[y0:y1, x0:x1][ins] = (a[..., None]*P[0] + b[..., None]*P[1] + c[..., None]*P[2])[ins]
    surf[y0:y1, x0:x1][ins] = tri.material_index
closed = np.zeros((S, S), dtype=bool)
for ox in (16, 304):  # closed islands: same positions as open ones, 416 px lower
    s_ = (slice(32, 800), slice(ox*2, (ox+256)*2))
    d_ = (slice(32 + 2*OFFSET, 800 + 2*OFFSET), slice(ox*2, (ox+256)*2))
    pos[d_] = pos[s_]; surf[d_] = surf[s_]; closed[d_] = surf[s_] >= 0

# ---- paint with smooth (about 1 texel) edges
x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
covered = surf >= 0
img = np.empty((S, S, 3), dtype=np.float32); img[...] = SKIN
img[covered & (z > 1.33) & (z < 1.93) & (np.abs(x) < .55)] = SHORTS
face = covered & (surf != 2) & (y > .2) & (z > 3.1) & (z < 3.6)   # surface 2 (mouth) stays plain skin
texel = np.where(surf == 1, 1/1500, 1/485).astype(np.float32)      # H per final texel: eyes, head

def fill(mask, sdf, colour):
    cov = (np.clip(.5 - sdf/texel, 0, 1) * mask)[..., None]
    img[...] = img*(1-cov) + colour*cov

def box(dx, dz, hw, hh):
    return np.maximum(np.abs(dx) - hw, np.abs(dz) - hh)

def oval(dx, dz, a, b, n=2.3):  # approximate signed distance to a superellipse
    r = (np.abs(dx/a)**n + np.abs(dz/b)**n) ** (1/n)
    gx = np.abs(dx/a)**(n-1)/a; gz = np.abs(dz/b)**(n-1)/b
    g = np.hypot(gx, gz) / np.maximum(r, 1e-6)**(n-1)
    return (r - 1) / np.maximum(g, 1e-6)

a_, b_ = W/2, HT/2
dx = np.abs(x) - SPACING/2          # positive = outer side
dz = z - EZ
fill(face, box(dx, dz - (b_ + BROW_GAP), a_*1.05, BROW_T/2), RIM)
opened = face & ~closed
fill(opened, oval(dx, dz, a_, b_), RIM)
fill(opened, np.maximum(oval(dx, dz, a_-RIM_T, b_-RIM_T), dx), BLACK)   # inner half
fill(opened, np.hypot(dx - a_*.36, dz + b_*.50) - GLINT_D/2, GLINT)
fill(face & closed, box(dx, dz, a_, LID_T/2), RIM)

cov = covered.reshape(2048, 2, 2048, 2).astype(np.float32)
n = cov.sum((1, 3))
alb = (img.reshape(2048, 2, 2048, 2, 3)*cov[..., None]).sum((1, 3)) / np.maximum(n, 1)[..., None]
have = n > 0
for _ in range(8):   # bleed past island edges
    acc = np.zeros_like(alb); cnt = np.zeros(have.shape, dtype=np.float32)
    for ax, sh_ in ((0, 1), (0, -1), (1, 1), (1, -1)):
        hv = np.roll(have, sh_, ax)
        acc += np.roll(alb, sh_, ax)*hv[..., None]; cnt += hv
    new = (~have) & (cnt > 0)
    alb[new] = acc[new]/cnt[new][:, None]; have |= new
alb[~have] = SKIN

def save_rgba(top_down, path):
    h, w = top_down.shape[:2]
    if top_down.shape[2] == 3:
        top_down = np.dstack([top_down, np.ones((h, w), dtype=np.float32)])
    im = bpy.data.images.new("T2_tmp", w, h, alpha=True)
    im.pixels.foreach_set(np.ascontiguousarray(top_down[::-1], dtype=np.float32).ravel())
    im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)

def load_rgba(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w*h*4, dtype=np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1].copy()

TEX = OUT + "/base_male_albedo_v2.png"
save_rgba(alb, TEX)

# ---- preview scene (copies of the approved mesh)
sc = bpy.data.scenes.new("BaseMale_Textured_v2"); bpy.context.window.scene = sc
sc.render.engine = bpy.data.scenes["BaseMale_Stage3_v3"].render.engine
sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_specular_highlight = False
sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'
image = bpy.data.images.load(TEX); image.pack()
mats = []
for nm in ("T2_body", "T2_eyes", "T2_mouth"):
    m = bpy.data.materials.new(nm); m.use_nodes = True
    nt = m.node_tree
    bsdf = next(k for k in nt.nodes if k.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 1.0
    node = nt.nodes.new("ShaderNodeTexImage"); node.image = image
    nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"]); nt.nodes.active = node
    mats.append(m)

def model(name, blink=False, hide_mouth=True):
    me = SRC.copy(); me.name = name
    for i, m in enumerate(mats):
        me.materials[i] = m
    if blink:
        uv = me.uv_layers.active.data
        for p in me.polygons:
            if p.material_index == 1:
                for li in p.loop_indices:
                    uv[li].uv.y -= OFFSET/2048
    if hide_mouth:
        b = bmesh.new(); b.from_mesh(me)
        bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index == 2], context='FACES')
        b.to_mesh(me); b.free()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    return o

full = model("BaseMale_textured_v2_full", hide_mouth=False)   # keeps all 3 surfaces for Stage 4
shown = model("T2_preview_default")
blinked = model("T2_preview_blink", blink=True)
for o in (full, shown, blinked):
    o.hide_render = True; o.hide_viewport = True

def camera(name, direction, height):
    cam = bpy.data.cameras.new(name); cam.type = 'ORTHO'
    o = bpy.data.objects.new(name, cam); sc.collection.objects.link(o)
    d = Vector(direction).normalized()
    o.location = Vector((0, 0, height)) + d*5
    o.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    return o
DIRS = {"front": (0, 1, 0), "three_quarter": (.7, .75, .18), "side": (1, 0, 0), "back": (0, -1, 0)}

def render(obj, name, direction, height, px, scale, file):
    obj.hide_render = False; obj.hide_viewport = False
    cam = camera(name, direction, height); cam.data.ortho_scale = scale; sc.camera = cam
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.render.filepath = f"{OUT}/{file}.png"
    bpy.ops.render.render(write_still=True, scene=sc.name)
    obj.hide_render = True; obj.hide_viewport = True
    return load_rgba(sc.render.filepath)

views = {n: render(shown, "T2_cam_"+n, d, .9, 1024, 1.95, n) for n, d in DIRS.items()}
hf = render(shown, "T2_cam_head", (0, 1, 0), 3.5*H, 1024, .56, "head_front")
hq = render(shown, "T2_cam_head_tq", (.62, .78, .06), 3.5*H, 1024, .56, "head_three_quarter")
hb = render(blinked, "T2_cam_blink", (0, 1, 0), 3.5*H, 1024, .56, "head_front_blink")
SMALL = 440                                      # one head (0.45 m) = 100 px
small = render(shown, "T2_cam_small", (0, 1, 0), .9, SMALL, H*SMALL/100, "small_front")
blank = np.zeros((1024, 1024, 4), dtype=np.float32)
pad = blank.copy(); pad[292:292+SMALL, 292:292+SMALL] = small
save_rgba(np.vstack([np.hstack([views[n] for n in ("front", "three_quarter", "side", "back")]),
                     np.hstack([hf, hq, hb, pad])]), OUT + "/sheet.png")

# ---- measurements
co = np.array([v.co for v in SRC.vertices]) / H
bm = bmesh.new(); bm.from_mesh(SRC); tree = BVHTree.FromBMesh(bm); bm.free()
def hit(o, d): return tree.ray_cast(Vector(o)*H, Vector(d))[0]
outer = hit((3, 0, 1.2), (-1, 0, 0)).x/H; inner = hit((0, 0, 1.2), (1, 0, 0)).x/H
hand = co[(co[:, 0] > 1.45) & (co[:, 2] > 2.2)]; foot = co[(co[:, 2] < .14) & (co[:, 0] > 0)]
print("mesh: height %.4f m, verts %d, faces %d, tris %d, surfaces %d" % (
    co[:, 2].max()*H, len(SRC.vertices), len(SRC.polygons), sum(len(p.vertices)-2 for p in SRC.polygons), len(SRC.materials)))
print("  tris per surface", [sum(len(p.vertices)-2 for p in SRC.polygons if p.material_index == i) for i in range(3)])
print("  H units: thigh %.3f hips %.3f hand w %.3f foot w %.3f span %.3f" % (
    outer-inner, 2*hit((.7, -.02, 1.7), (-1, 0, 0)).x/H, np.ptp(hand[:, 1]), np.ptp(foot[:, 0]), 2*co[:, 0].max()))

t = load_rgba(TEX)[..., :3]
def near(a, c, tol=.02): return np.abs(a - c).max(2) < tol
PXW, PXH = 256/.17, 384/.2575
for label, ox, to_x in (("left", 16, lambda u: -.085 - u/PXW), ("right", 304, lambda u: .255 - u/PXW)):
    ys, xs = np.nonzero(~near(t[16:400, ox:ox+256], SKIN, .12))
    w_, h_ = (xs.max()-xs.min()+1)/PXW, (ys.max()-ys.min()+1)/PXH
    print("eye %s: w %.3f h %.3f centre x %.3f z %.3f H" % (
        label, w_, h_, to_x((xs.max()+xs.min()+1)/2), 3.41 - (ys.max()+ys.min()+1)/2/PXH))
    ys, xs = np.nonzero(~near(t[432:816, ox:ox+256], SKIN, .12))
    print("  lid line: w %.3f thickness %.3f H, z %.3f" % (
        (xs.max()-xs.min()+1)/PXW, (ys.max()-ys.min()+1)/PXH, 3.41 - (ys.max()+ys.min()+1)/2/PXH))
m = t[890:966, 314:550]
print("mouth island colour min/max", np.round(m.min((0, 1))*255), np.round(m.max((0, 1))*255))
for n_, c in (("black", BLACK), ("rim", RIM), ("glint", GLINT)):
    print(n_, "exact pixels", int(near(t, c, .003).sum()))
print("albedo", t.shape)

for o in (full, blinked):
    o.hide_render = True; o.hide_viewport = True
shown.hide_render = False; shown.hide_viewport = False
sc.camera = sc.collection.objects["T2_cam_head"]
q = OUT + "/base_male_textured_v2.blend"
bpy.ops.wm.save_as_mainfile(filepath=q, copy=True)
print("saved", os.path.getsize(q))
