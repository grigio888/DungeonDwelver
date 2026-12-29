"""Paint and render three eye variants (texture only) on the approved v3 retopology. Run inside Blender.
H = one head = 0.45 m. Character faces +Y. Geometry and UVs are never edited (renders use copies).
Skin and shorts are flat placeholder fills.
"""
import bpy, bmesh, math, os
import numpy as np
from mathutils import Vector

H = 0.45
OUT = "/var/home/ps5/Desktop/testing/art-source/base_male/eye_variants"
assert not any(f.endswith((".png", ".blend")) for f in os.listdir(OUT))
assert "BaseMale_EyeVariants" not in bpy.data.scenes
SRC = bpy.data.scenes["BaseMale_Stage3_v3"].collection.objects["BaseMale_body_v3"].data

def hexc(h):
    return np.array([int(h[i:i+2], 16) for i in (1, 3, 5)], dtype=np.float32) / 255

SKIN, SHORTS = hexc("#c49b84"), hexc("#454548")
BLACK, RIM, GLINT = hexc("#000000"), hexc("#55251a"), hexc("#80a387")
SOFT = RIM * 0.6 + SKIN * 0.4
EZ = 3.28
VARIANTS = {
    "v1_sprite":   dict(w=.09, h=.17, spacing=.30, glint=.024, soft=False),
    "v2_enlarged": dict(w=.11, h=.20, spacing=.34, glint=.028, soft=False),
    "v3_soft":     dict(w=.11, h=.20, spacing=.34, glint=.040, soft=True),
}
RIM_T, BROW_T, BROW_GAP, LID_T = .011, .018, .045, .022
OFFSET = 416  # open island -> closed island, pixels

# ---- bake 3D position and surface id into UV space (2x supersampled)
S = 4096
pos = np.zeros((S, S, 3), dtype=np.float32)
surf = np.full((S, S), -1, dtype=np.int8)
uvd = SRC.uv_layers.active.data
SRC.calc_loop_triangles()
for tri in SRC.loop_triangles:
    mi = tri.material_index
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
    surf[y0:y1, x0:x1][ins] = mi
# closed-eye islands have no geometry: same positions as the open islands, 416 px lower
closed = np.zeros((S, S), dtype=bool)
for ox in (16, 304):
    src_ = (slice(16*2, 400*2), slice(ox*2, (ox+256)*2))
    dst_ = (slice((16+OFFSET)*2, (400+OFFSET)*2), slice(ox*2, (ox+256)*2))
    pos[dst_] = pos[src_]; surf[dst_] = surf[src_]; closed[dst_] = surf[src_] >= 0

def paint(p):
    img = np.empty((S, S, 3), dtype=np.float32); img[...] = SKIN
    x, y, z = pos[..., 0], pos[..., 1], pos[..., 2]
    covered = surf >= 0
    img[covered & (z > 1.33) & (z < 1.93) & (np.abs(x) < .55)] = SHORTS
    face = covered & (surf != 2) & (y > .2) & (z > 3.1) & (z < 3.6)
    cx = p["spacing"]/2; a, b = p["w"]/2, p["h"]/2
    dx = np.abs(x) - cx          # positive = towards the outer side
    dz = z - EZ
    # flat brow, painted
    brow_z = b + BROW_GAP
    img[face & (np.abs(dx) <= a*1.05) & (np.abs(dz - brow_z) <= BROW_T/2)] = RIM
    # open eye: rim, black inner half, dark-red outer half, one glint
    r = (np.abs(dx/a)**2.3 + np.abs(dz/b)**2.3)
    eye = face & ~closed & (r <= 1)
    img[eye] = RIM
    inner = (np.abs(dx/(a-RIM_T))**2.3 + np.abs(dz/(b-RIM_T))**2.3) <= 1
    img[eye & inner & (dx < 0)] = BLACK
    if p["soft"]:
        t = np.clip((-dz/b - .35)/.45, 0, 1)[..., None]   # lower lid fades to a softer tone
        m = eye & (dz < 0)
        img[m] = (img*(1-t) + SOFT*t)[m]
    g = p["glint"]/2
    img[eye & (((dx - a*.36)**2 + (dz + b*.50)**2) <= g*g)] = GLINT
    # closed eye: flat lid line, same width as the open eye
    img[face & closed & (np.abs(dx) <= a) & (np.abs(dz) <= LID_T/2)] = RIM
    # downsample and bleed past island edges
    cov = covered.reshape(2048, 2, 2048, 2).astype(np.float32)
    col = img.reshape(2048, 2, 2048, 2, 3)
    n = cov.sum((1, 3))
    out = (col*cov[..., None]).sum((1, 3)) / np.maximum(n, 1)[..., None]
    have = n > 0
    for _ in range(8):
        acc = np.zeros_like(out); cnt = np.zeros(have.shape, dtype=np.float32)
        for ax, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
            hv = np.roll(have, sh, ax)
            acc += np.roll(out, sh, ax)*hv[..., None]; cnt += hv
        new = (~have) & (cnt > 0)
        out[new] = acc[new]/cnt[new][:, None]; have |= new
    out[~have] = SKIN
    return out

def save_rgba(arr_top_down, path):
    h, w = arr_top_down.shape[:2]
    if arr_top_down.shape[2] == 3:
        arr_top_down = np.dstack([arr_top_down, np.ones((h, w), dtype=np.float32)])
    im = bpy.data.images.new("EV_tmp", w, h, alpha=True)
    im.pixels.foreach_set(np.ascontiguousarray(arr_top_down[::-1], dtype=np.float32).ravel())
    im.filepath_raw = path; im.file_format = 'PNG'; im.save(); bpy.data.images.remove(im)

def load_rgba(path):
    im = bpy.data.images.load(path, check_existing=False)
    w, h = im.size
    a = np.empty(w*h*4, dtype=np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1].copy()

# ---- preview scene: copies of the approved mesh, mouth surface hidden (its default)
sc = bpy.data.scenes.new("BaseMale_EyeVariants"); bpy.context.window.scene = sc
sc.render.engine = bpy.data.scenes["BaseMale_Stage3_v3"].render.engine
sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_specular_highlight = False
sc.view_settings.view_transform = 'Standard'; sc.render.film_transparent = True
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'

def preview(tag, tex_path, blink):
    me = SRC.copy(); me.name = "EV_" + tag
    img = bpy.data.images.load(tex_path, check_existing=True)
    for i in range(len(me.materials)):
        m = bpy.data.materials.new(f"EV_{tag}_{i}"); m.use_nodes = True
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Roughness"].default_value = 1.0
        node = nt.nodes.new("ShaderNodeTexImage"); node.image = img
        nt.links.new(node.outputs["Color"], bsdf.inputs["Base Color"]); nt.nodes.active = node
        me.materials[i] = m
    if blink:  # exactly the runtime swap: eye surface UVs shifted down 416 px
        uv = me.uv_layers.active.data
        for p in me.polygons:
            if p.material_index == 1:
                for li in p.loop_indices:
                    uv[li].uv.y -= OFFSET/2048
    b = bmesh.new(); b.from_mesh(me)
    bmesh.ops.delete(b, geom=[f for f in b.faces if f.material_index == 2], context='FACES')
    b.to_mesh(me); b.free()
    o = bpy.data.objects.new("EV_" + tag, me); sc.collection.objects.link(o)
    o.hide_render = True; o.hide_viewport = True
    return o

def camera(name, direction):
    cam = bpy.data.cameras.new(name); cam.type = 'ORTHO'
    o = bpy.data.objects.new(name, cam); sc.collection.objects.link(o)
    d = Vector(direction).normalized()
    o.location = Vector((0, 0, 3.5*H)) + d*5
    o.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    return o
front = camera("EV_cam_front", (0, 1, 0))
tq = camera("EV_cam_three_quarter", (.62, .78, .06))

def render(obj, cam, px, scale, path):
    obj.hide_render = False; obj.hide_viewport = False
    cam.data.ortho_scale = scale; sc.camera = cam
    sc.render.resolution_x = sc.render.resolution_y = px
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True, scene=sc.name)
    obj.hide_render = True; obj.hide_viewport = True
    return load_rgba(path)

BG = np.array([.55, .6, .65], dtype=np.float32)
def over(a):
    return np.dstack([a[..., :3]*a[..., 3:] + BG*(1 - a[..., 3:]), np.ones(a.shape[:2], dtype=np.float32)])

def row(front_img, tq_img, small_img):
    panel = np.zeros((768, 384, 4), dtype=np.float32); panel[..., :3] = BG; panel[..., 3] = 1
    panel[80:240, 112:272] = over(small_img)                       # 1:1, head about 100 px
    big = np.repeat(np.repeat(over(small_img), 2, 0), 2, 1)        # 2x, no filtering
    panel[360:680, 32:352] = big
    half = lambda a: a.reshape(768, 2, 768, 2, 4).mean((1, 3))     # 1536 -> 768
    return np.hstack([over(half(front_img)), over(half(tq_img)), panel])

SMALL_PX, SMALL_SCALE = 160, H*160/100   # head (1 H) = 100 px
rows = {}
for tag, p in VARIANTS.items():
    tex = f"{OUT}/{tag}_albedo.png"
    save_rgba(paint(p), tex)
    o = preview(tag, tex, False)
    f = render(o, front, 1536, .56, f"{OUT}/{tag}_head_front.png")
    t = render(o, tq, 1536, .56, f"{OUT}/{tag}_head_three_quarter.png")
    s = render(o, front, SMALL_PX, SMALL_SCALE, f"{OUT}/{tag}_small_front.png")
    render(o, tq, SMALL_PX, SMALL_SCALE, f"{OUT}/{tag}_small_three_quarter.png")
    rows[tag] = row(f, t, s)
    save_rgba(rows[tag], f"{OUT}/{tag}_sheet.png")
save_rgba(np.vstack(list(rows.values())), f"{OUT}/compare_sheet.png")
for tag in VARIANTS:
    a = load_rgba(f"{OUT}/{tag}_albedo.png")
    print(tag, "albedo colours present:", {n: int((np.abs(a[..., :3]-c).max(2) < .006).sum())
          for n, c in (("black", BLACK), ("rim", RIM), ("glint", GLINT))})
sc.camera = front
