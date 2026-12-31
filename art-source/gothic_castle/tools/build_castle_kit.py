"""Gothic castle kit, owner A: walls (bevelled ashlar), doorway with voussoirs, pillar, floor flags, vault bays.

Design values and naming: art-source/gothic_castle/KIT.md (read it first).
Run inside Blender 5.3 (the live session):

    ns = {}
    exec(compile(open(THIS_FILE).read(), THIS_FILE, "exec"), ns)
    ns["build_textures_and_materials"]()
    ns["build_all"]()
    ns["export_all"]()

Construction rules (v2):
- Every block or solid is built on its own temporary bmesh, bevelled, normal-fixed per solid, then merged.
  Nothing is recalculated across the whole piece, so mixed orientation cannot occur.
- Masonry is ashlar: 10 courses of 0.52 m, blocks 1.15 m wide (joints at 0, 1.15, 2.3 on even courses,
  0.575 and 1.725 on odd courses), mortar joints 0.03 m. Joints on the piece boundary are inset by half
  the joint width only where the course has a joint there, so neighbouring pieces tile without a seam.
- Blocks sit proud of a recessed mortar bed (bed face at y = 0.47, block face at y = 0.55).
  Front edges of blocks are bevelled; edges on the piece boundary (x = 0, x = G, z = 0, z = HW) are not,
  so the seam stays clean.
"""

import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Vector

ROOT = "/var/home/ps5/Desktop/testing"
OUT_DIR = os.path.join(ROOT, "assets/models/castle_kit")
SRC_DIR = os.path.join(ROOT, "art-source/gothic_castle")
TEX_PATH = os.path.join(SRC_DIR, "textures", "castle_masonry_albedo.png")
SOURCE_BLEND = os.path.join(SRC_DIR, "castle_kit_owner_a.blend")

# Grid and dimensions (KIT.md sections 1 and 4)
G = 2.3              # grid cell
T = 0.55             # wall thickness (block face)
HW = 5.2             # wall height / spring line
TILE = 2.3           # texture tile in metres
ROOM_RISE = 2.0      # room groin rise (crown 7.2)
CORR_RISE = 1.85     # corridor barrel rise (> half-span 1.75, so truly pointed)
DOOR_X0 = 0.55       # doorway opening, clear 3.5 m centred in 4.6 m
DOOR_X1 = 4.05
DOOR_SPRING = 3.15   # pointed arch needs rise > half-span: 5.05 - 3.15 = 1.9
DOOR_APEX = 5.05
VOUSS_T = 0.06       # voussoir protrusion beyond block face
VOUSS_RING = 0.14    # voussoir radial depth

# Masonry construction
MORT_Y = 0.47        # mortar bed front face (recessed behind block face T)
BLOCK_D = 0.08       # block depth on both faces; the mortar bed runs from BLOCK_D to MORT_Y
NICHE_BACK_Y = 0.30  # niche back (0.25 deep from the block face)
VAULT_T = 0.15       # vault shell thickness (closed slab: it casts shadows from both sides)
COURSE = HW / 10.0   # 0.52 m
JH = 0.015           # half mortar joint (joint = 0.03 m)
BEV_W = 0.03         # bevel width on block fronts
BEV_SEG = 2          # bevel segments (smooth)
FLAG_T = 0.10        # floor flag thickness

MAT_SLOTS = {"castle_wall": 0.92, "castle_floor": 0.95, "castle_vault": 0.95, "castle_trim": 0.90}

# ---------------------------------------------------------------- textures and materials


def make_masonry_texture(path=TEX_PATH, n=1024, seed=11):
    """Soft matte stone surface, tileable over TILE metres (no mortar lines: joints are geometry)."""
    rng = np.random.default_rng(seed)
    os.makedirs(os.path.dirname(path), exist_ok=True)

    def value_noise(cells):
        g = rng.random((cells + 1, cells + 1))
        g[-1, :] = g[0, :]
        g[:, -1] = g[:, 0]
        p = np.linspace(0, cells, n, endpoint=False)
        i0 = np.floor(p).astype(int)
        f = p - i0
        f = f * f * (3 - 2 * f)
        A = g[np.ix_(i0, i0)]
        B = g[np.ix_(i0, i0 + 1)]
        C = g[np.ix_(i0 + 1, i0)]
        D = g[np.ix_(i0 + 1, i0 + 1)]
        fx = f[None, :]
        fy = f[:, None]
        return (A * (1 - fx) + B * fx) * (1 - fy) + (C * (1 - fx) + D * fx) * fy

    noise = 0.45 * value_noise(4) + 0.3 * value_noise(16) + 0.15 * value_noise(64) + 0.1 * value_noise(256)
    lum = 0.46 + 0.10 * (noise - 0.5)
    arr = np.ones((n, n, 4), dtype=np.float32)
    arr[..., 0] = lum * 0.99
    arr[..., 1] = lum
    arr[..., 2] = lum * 1.02
    arr = np.clip(arr, 0, 1)
    old = bpy.data.images.get("castle_masonry_albedo")
    if old:
        bpy.data.images.remove(old)
    img = bpy.data.images.new("castle_masonry_albedo", n, n, alpha=False)
    img.pixels.foreach_set(arr.ravel().astype(np.float32))
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    return img


def build_textures_and_materials():
    img = make_masonry_texture()
    mats = {}
    for name, rough in MAT_SLOTS.items():
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0
        m.use_backface_culling = True
        mats[name] = m
    soot = bpy.data.materials.get("castle_soot") or bpy.data.materials.new("castle_soot")
    soot.use_nodes = True
    sb = next(n for n in soot.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    sb.inputs["Base Color"].default_value = (0.03, 0.025, 0.02, 1.0)
    sb.inputs["Roughness"].default_value = 0.95
    soot.use_backface_culling = True
    mats["castle_soot"] = soot
    return mats


def mat(name):
    m = bpy.data.materials.get(name)
    if m is None:
        raise RuntimeError(f"material {name} missing: run build_textures_and_materials() first")
    return m


# ---------------------------------------------------------------- bmesh helpers


def add_box(bm, x0, x1, y0, y1, z0, z1, mi=0, mi_back=None):
    """Axis-aligned box. Faces on +Y use mi_back when given."""
    v = [bm.verts.new(p) for p in [
        (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
        (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    back = mi if mi_back is None else mi_back
    spec = [([0, 3, 2, 1], mi), ([4, 5, 6, 7], mi), ([0, 1, 5, 4], mi),
            ([2, 3, 7, 6], back), ([0, 4, 7, 3], mi), ([1, 2, 6, 5], mi)]
    for idx, m in spec:
        f = bm.faces.new([v[i] for i in idx])
        f.material_index = m


def extrude_poly_y(bm, pts, y0, y1, mi=0):
    """Extrude a simple XZ polygon (list of (x, z)) between y0 and y1."""
    n = len(pts)
    a = [bm.verts.new((x, y0, z)) for x, z in pts]
    b = [bm.verts.new((x, y1, z)) for x, z in pts]
    bm.faces.new(a).material_index = mi
    bm.faces.new(b[::-1]).material_index = mi
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([a[i], a[j], b[j], b[i]]).material_index = mi


def prism(bm, r, n, z0, z1, mi=0):
    ring0 = [bm.verts.new((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z0)) for k in range(n)]
    ring1 = [bm.verts.new((r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), z1)) for k in range(n)]
    for k in range(n):
        kk = (k + 1) % n
        bm.faces.new([ring0[k], ring0[kk], ring1[kk], ring1[k]]).material_index = mi
    bm.faces.new(ring0[::-1]).material_index = mi
    bm.faces.new(ring1).material_index = mi


def lathe(bm, profile, seg, mi_of_seg, cap_mi):
    rings = []
    for r, z in profile:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z))
                      for k in range(seg)])
    for i in range(len(rings) - 1):
        mi = mi_of_seg(i)
        for k in range(seg):
            kk = (k + 1) % seg
            bm.faces.new([rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k]]).material_index = mi
    bm.faces.new(rings[0][::-1]).material_index = cap_mi
    bm.faces.new(rings[-1]).material_index = cap_mi


def grid_shell(bm, xs, ys, zf, mi=0):
    """Vault surface z = zf(x, y) over a grid; normals forced downward (seen from below)."""
    grid = [[bm.verts.new((x, y, zf(x, y))) for y in ys] for x in xs]
    faces = []
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            f = bm.faces.new([grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]])
            f.material_index = mi
            faces.append(f)
    for f in faces:
        f.normal_update()
        if f.normal.z > 0:
            f.normal_flip()
    return faces


def vault_solid(main, xs, ys, zf, thick, mi=0):
    """Closed vault slab: underside z = zf(x, y), extrados thick above it, sides on the grid boundary.

    Closed, so it casts shadows from both sides (a single-sided shell lets sunlight through)."""
    t = bmesh.new()
    nx, ny = len(xs), len(ys)
    bot = [[t.verts.new((x, y, zf(x, y))) for y in ys] for x in xs]
    top = [[t.verts.new((x, y, zf(x, y) + thick)) for y in ys] for x in xs]
    for i in range(nx - 1):
        for j in range(ny - 1):
            t.faces.new([bot[i][j], bot[i + 1][j], bot[i + 1][j + 1], bot[i][j + 1]]).material_index = mi
            t.faces.new([top[i][j], top[i][j + 1], top[i + 1][j + 1], top[i + 1][j]]).material_index = mi
    for j in range(ny - 1):
        for i in (0, nx - 1):
            t.faces.new([bot[i][j], bot[i][j + 1], top[i][j + 1], top[i][j]]).material_index = mi
    for i in range(nx - 1):
        for j in (0, ny - 1):
            t.faces.new([bot[i][j], bot[i + 1][j], top[i + 1][j], top[i][j]]).material_index = mi
    finish_solid(t, main)


def sweep_rib(bm, path, w, d, mi):
    """Rectangular rib (width w across, depth d down) swept along a 3D polyline."""
    n = len(path)
    rings = []
    for i, p in enumerate(path):
        a = Vector(path[max(i - 1, 0)])
        b = Vector(path[min(i + 1, n - 1)])
        t = (b - a).normalized()
        L = t.cross(Vector((0, 0, 1)))
        if L.length < 1e-9:
            L = Vector((1, 0, 0))
        L.normalize()
        P = Vector(p)
        up = Vector((0, 0, 0.04))
        dn = Vector((0, 0, -d))
        rings.append([bm.verts.new(P + L * (w / 2) + up), bm.verts.new(P + L * (w / 2) + dn),
                      bm.verts.new(P - L * (w / 2) + dn), bm.verts.new(P - L * (w / 2) + up)])
    faces = []
    for i in range(n - 1):
        for k in range(4):
            kk = (k + 1) % 4
            f = bm.faces.new([rings[i][k], rings[i][kk], rings[i + 1][kk], rings[i + 1][k]])
            f.material_index = mi
            faces.append(f)
    faces.append(bm.faces.new(rings[0]))
    faces.append(bm.faces.new(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    return faces


def dedupe(bm):
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)
    bm.verts.index_update()
    bm.faces.index_update()
    counts = {}
    keys = []
    for f in bm.faces:
        k = frozenset(v.index for v in f.verts)
        keys.append(k)
        counts[k] = counts.get(k, 0) + 1
    dup = [f for f, k in zip(list(bm.faces), keys) if counts[k] > 1]
    if dup:
        bmesh.ops.delete(bm, geom=dup, context="FACES")
    loose = [e for e in bm.edges if not e.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="EDGES")


def bevel_front(tb, axis, val, excl, width=BEV_W, segs=BEV_SEG):
    """Bevel the edges that lie on the plane coord[axis] == val, except those lying on an excluded plane.

    excl: list of (axis, value). Boundary planes are excluded so neighbouring pieces meet without a seam.
    """
    es = []
    for e in tb.edges:
        a, b = e.verts
        if abs(a.co[axis] - val) > 1e-7 or abs(b.co[axis] - val) > 1e-7:
            continue
        skip = False
        for ax, pv in excl:
            if abs(a.co[ax] - pv) < 1e-7 and abs(b.co[ax] - pv) < 1e-7:
                skip = True
                break
        if not skip:
            es.append(e)
    if es:
        bmesh.ops.bevel(tb, geom=es, offset=width, offset_type="OFFSET", segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)


def bevel_all(tb, width=0.04, segs=2):
    bmesh.ops.bevel(tb, geom=list(tb.edges), offset=width, offset_type="OFFSET", segments=segs,
                    profile=0.5, affect="EDGES", clamp_overlap=True)


def merge_into(main, temp):
    vmap = {}
    for v in temp.verts:
        vmap[v] = main.verts.new(v.co)
    for f in temp.faces:
        nf = main.faces.new([vmap[v] for v in f.verts])
        nf.material_index = f.material_index
    temp.free()


def finish_solid(temp, main, bevel=None):
    """Bevel (optional), fix normals of this one closed solid, merge into the piece."""
    if bevel is not None:
        bevel(temp)
    bmesh.ops.recalc_face_normals(temp, faces=list(temp.faces))
    merge_into(main, temp)


def box_uv(bm):
    """World-space box projection in metres, divided by the tile size."""
    bm.normal_update()
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            p = l.vert.co
            if ax == 2:
                u, v = p.x, p.y
            elif ax == 0:
                u, v = p.y, p.z
            else:
                u, v = p.x, p.z
            l[uvl].uv = (u / TILE, v / TILE)


def tri_count(obj):
    me = obj.data
    return sum(len(p.vertices) - 2 for p in me.polygons)


# ---------------------------------------------------------------- arch, vault and layout math


def arch_params(a, h):
    """Two-centre pointed arch: half-span a, rise h. Returns (radius, centre offset from axis)."""
    R = (a * a + h * h) / (2 * a)
    return R, a - R


def arch_rise(u, a, h):
    u = abs(u)
    if u > a:
        return 0.0
    R, cx = arch_params(a, h)
    v = R * R - (u - cx) ** 2
    return math.sqrt(v) if v > 0 else 0.0


def door_arch(x0, x1, zs, za, n=4):
    """Pointed doorway arch from left spring to right spring. Returns (inner pts, centres, radius)."""
    xc = (x0 + x1) / 2
    a = (x1 - x0) / 2
    h = za - zs
    R, cx = arch_params(a, h)
    cL = (xc - cx, zs)
    cR = (xc + cx, zs)
    phiL = math.atan2(h, cx)
    phiR = math.atan2(h, -cx)
    pts, cen = [], []
    for k in range(n + 1):
        phi = math.pi + (phiL - math.pi) * k / n
        pts.append((cL[0] + R * math.cos(phi), cL[1] + R * math.sin(phi)))
        cen.append(cL)
    for k in range(1, n + 1):
        phi = phiR * (1 - k / n)
        pts.append((cR[0] + R * math.cos(phi), cR[1] + R * math.sin(phi)))
        cen.append(cR)
    pts[n] = (xc, za)
    pts[0] = (x0, zs)
    pts[-1] = (x1, zs)
    return pts, cen, R


def course_rows():
    """Yield (z0, z1) for the 10 courses; joints inset by JH except at the piece top and bottom."""
    rows = []
    for k in range(10):
        z0 = k * COURSE + (JH if k > 0 else 0.0)
        z1 = (k + 1) * COURSE - (JH if k < 9 else 0.0)
        rows.append((z0, z1))
    return rows


def wall_block_rects():
    """(x0, x1, z0, z1) for every ashlar block of a full 2.3 m wall face."""
    out = []
    for k, (z0, z1) in enumerate(course_rows()):
        if k % 2 == 0:
            segs = [(JH, G / 2 - JH), (G / 2 + JH, G - JH)]          # joints at 0, G/2, G
        else:
            segs = [(0.0, G / 4 - JH), (G / 4 + JH, 3 * G / 4 - JH), (3 * G / 4 + JH, G)]  # joints at G/4, 3G/4
        for a, b in segs:
            out.append((a, b, z0, z1))
    return out


def rect_minus(r, h):
    """Subtract rectangle h from rectangle r; both are (x0, x1, z0, z1). Returns up to 4 rectangles."""
    x0, x1, z0, z1 = r
    hx0, hx1, hz0, hz1 = h
    if hx1 <= x0 or hx0 >= x1 or hz1 <= z0 or hz0 >= z1:
        return [r]
    out = []
    if hz1 < z1:
        out.append((x0, x1, max(z0, hz1), z1))
    if hz0 > z0:
        out.append((x0, x1, z0, min(z1, hz0)))
    mz0, mz1 = max(z0, hz0), min(z1, hz1)
    if hx0 > x0:
        out.append((x0, min(x1, hx0), mz0, mz1))
    if hx1 < x1:
        out.append((max(x0, hx1), x1, mz0, mz1))
    return out


# ---------------------------------------------------------------- piece builders (return spec dicts)

WALL_EXCL = [(0, 0.0), (0, G), (2, 0.0), (2, HW)]   # boundary planes: no bevel, seamless tiling


def spec_wall(kind):
    holes = []
    if kind == "slit":
        holes = [(G / 2 - 0.125, G / 2 + 0.125, 2.4, 4.0, "through")]
    elif kind == "niche":
        holes = [(0.75, 1.55, 2.0, 3.2, "niche")]
    cut = [h[:4] for h in holes]
    main = bmesh.new()
    # recessed mortar bed between the two block faces, cut around openings
    slab = [(0.0, G, 0.0, HW)]
    for h in cut:
        slab = [p for r in slab for p in rect_minus(r, h)]
    for r in slab:
        t = bmesh.new()
        add_box(t, r[0], r[1], BLOCK_D, MORT_Y, r[2], r[3], mi=0)
        finish_solid(t, main)
    # niche back (soot) sits deeper than the bed, on the front only
    for h in holes:
        if h[4] == "niche":
            t = bmesh.new()
            add_box(t, h[0], h[1], BLOCK_D, NICHE_BACK_Y, h[2], h[3], mi=0, mi_back=1)
            finish_solid(t, main)
    # bevelled ashlar on the room face (front) and on the outer face (back), cut around openings
    for r in wall_block_rects():
        pieces = [r]
        for h in cut:
            pieces = [p for q in pieces for p in rect_minus(q, h)]
        for p in pieces:
            t = bmesh.new()
            add_box(t, p[0], p[1], MORT_Y, T, p[2], p[3], mi=0)
            finish_solid(t, main, bevel=lambda tb: bevel_front(tb, 1, T, WALL_EXCL))
            t = bmesh.new()
            add_box(t, p[0], p[1], 0.0, BLOCK_D, p[2], p[3], mi=0)
            finish_solid(t, main, bevel=lambda tb: bevel_front(tb, 1, 0.0, WALL_EXCL))
    proxy = bmesh.new()
    add_box(proxy, 0, G, 0, T, 0, HW)
    return dict(bm=main, mats=["castle_wall", "castle_soot"], proxies=[("-convcolonly", proxy)],
                dedupe=False, bevel=False, recalc=False)


def spec_doorway():
    main = bmesh.new()
    pts, cen, R = door_arch(DOOR_X0, DOOR_X1, DOOR_SPRING, DOOR_APEX)
    outline = [(0.0, 0.0), (DOOR_X0, 0.0)] + pts + [(DOOR_X1, 0.0), (2 * G, 0.0), (2 * G, HW), (0.0, HW)]
    # recessed mortar bed for the whole face, opening included (gives the arch reveal depth)
    t = bmesh.new()
    extrude_poly_y(t, outline, BLOCK_D, MORT_Y, mi=0)
    finish_solid(t, main)
    # jambs on both faces: one bevelled block per course, same rows and joint insets as the walls
    for k, (z0, z1) in enumerate(course_rows()):
        a = JH if k % 2 == 0 else 0.0                      # wall-edge joint on even courses
        b = 2 * G - (JH if k % 2 == 0 else 0.0)
        for x0, x1 in [(a, DOOR_X0), (DOOR_X1, b)]:
            t = bmesh.new()
            add_box(t, x0, x1, MORT_Y, T, z0, z1, mi=0)
            finish_solid(t, main, bevel=lambda tb: bevel_front(tb, 1, T, WALL_EXCL))
            t = bmesh.new()
            add_box(t, x0, x1, 0.0, BLOCK_D, z0, z1, mi=0)
            finish_solid(t, main, bevel=lambda tb: bevel_front(tb, 1, 0.0, WALL_EXCL))
    # spandrel on both faces: one bevelled stone above the arch, spring line to wall top
    sp = list(pts) + [(DOOR_X1, HW), (DOOR_X0, HW)]
    t = bmesh.new()
    extrude_poly_y(t, sp, MORT_Y, T, mi=0)
    finish_solid(t, main, bevel=lambda tb: bevel_front(tb, 1, T, [(2, HW)]))
    t = bmesh.new()
    extrude_poly_y(t, sp, 0.0, BLOCK_D, mi=0)
    finish_solid(t, main, bevel=lambda tb: bevel_front(tb, 1, 0.0, [(2, HW)]))
    # eight voussoirs around the arch on each face, protruding VOUSS_T, each bevelled
    outer = []
    for p, c in zip(pts, cen):
        ux, uz = (p[0] - c[0]) / R, (p[1] - c[1]) / R
        oz = min(p[1] + VOUSS_RING * uz, HW - 0.01)
        outer.append((p[0] + VOUSS_RING * ux, oz))
    for k in range(len(pts) - 1):
        quad = [pts[k], pts[k + 1], outer[k + 1], outer[k]]
        t = bmesh.new()
        extrude_poly_y(t, quad, T, T + VOUSS_T, mi=1)
        finish_solid(t, main, bevel=lambda tb: bevel_front(tb, 1, T + VOUSS_T, [], width=0.02))
        t = bmesh.new()
        extrude_poly_y(t, quad, -VOUSS_T, 0.0, mi=1)
        finish_solid(t, main, bevel=lambda tb: bevel_front(tb, 1, -VOUSS_T, [], width=0.02))
    proxy = bmesh.new()
    add_box(proxy, 0, DOOR_X0, 0, T, 0, HW)
    add_box(proxy, DOOR_X1, 2 * G, 0, T, 0, HW)
    add_box(proxy, DOOR_X0, DOOR_X1, 0, T, DOOR_SPRING, HW)
    return dict(bm=main, mats=["castle_wall", "castle_trim"], proxies=[("-colonly", proxy)],
                dedupe=False, bevel=False, recalc=False)


def spec_pillar():
    main = bmesh.new()
    # square plinth with bevelled edges
    t = bmesh.new()
    add_box(t, -0.45, 0.45, -0.45, 0.45, 0.0, 0.28, mi=1)
    finish_solid(t, main, bevel=lambda tb: bevel_all(tb, 0.035, 2))
    # round shaft with a bell at each end (lathe)
    t = bmesh.new()
    lathe(t, [(0.40, 0.28), (0.36, 0.36), (0.36, 4.70), (0.42, 4.80), (0.42, 4.90)], 16,
          lambda i: 0, cap_mi=0)
    finish_solid(t, main)
    # square abacus with bevelled edges
    t = bmesh.new()
    add_box(t, -0.46, 0.46, -0.46, 0.46, 4.90, HW, mi=1)
    finish_solid(t, main, bevel=lambda tb: bevel_all(tb, 0.035, 2))
    proxy = bmesh.new()
    prism(proxy, 0.36, 12, 0.0, HW)
    return dict(bm=main, mats=["castle_wall", "castle_trim"], proxies=[("-convcolonly", proxy)],
                dedupe=False, bevel=False, recalc=False)


def spec_floor(cracked=False):
    """2x2 grid of full-depth bevelled flags per cell, joints at 0, G/2, G (inset JH, open gap)."""
    main = bmesh.new()
    spans = [(JH, G / 2 - JH), (G / 2 + JH, G - JH)]
    for i, (ax0, ax1) in enumerate(spans):
        for j, (ay0, ay1) in enumerate(spans):
            ztop = -0.03 if (cracked and (i, j) == (1, 0)) else 0.0   # one sunken flag in the cracked variant
            t = bmesh.new()
            add_box(t, ax0, ax1, ay0, ay1, -0.5, ztop, mi=0)
            finish_solid(t, main, bevel=lambda tb, zt=ztop: bevel_front(tb, 2, zt, []))
    proxy = bmesh.new()
    add_box(proxy, 0, G, 0, G, -0.5, 0.0)
    return dict(bm=main, mats=["castle_floor"], proxies=[("-convcolonly", proxy)],
                dedupe=False, bevel=False, recalc=False)


def spec_vault_cross():
    bm = bmesh.new()
    a = G / 2
    c = G / 2
    zf = lambda x, y: HW + min(arch_rise(x - c, a, ROOM_RISE), arch_rise(y - c, a, ROOM_RISE))
    xs = [G * i / 16 for i in range(17)]
    vault_solid(bm, xs, xs, zf, VAULT_T, mi=0)
    for sgn in (1.0, -1.0):
        path = []
        for k in range(25):
            t = -1 + 2 * k / 24
            path.append((c + t * a, c + sgn * t * a, HW + arch_rise(t * a, a, ROOM_RISE)))
        sweep_rib(bm, path, 0.18, 0.24, mi=1)
    return dict(bm=bm, mats=["castle_vault", "castle_trim"], proxies=[], bevel=False, dedupe=False, recalc=False)


def spec_vault_barrel():
    bm = bmesh.new()
    a = G / 2 - T
    c = G
    zf = lambda x, y: HW + arch_rise(y - c, a, CORR_RISE)
    xs = [G * i / 8 for i in range(9)]
    ys = [T + (2 * G - 2 * T) * j / 24 for j in range(25)]
    vault_solid(bm, xs, ys, zf, VAULT_T, mi=0)
    for x in (0.0, G):
        path = [(x, y, zf(x, y)) for y in ys]
        sweep_rib(bm, path, 0.22, 0.2, mi=1)
    return dict(bm=bm, mats=["castle_vault", "castle_trim"], proxies=[], bevel=False, dedupe=False, recalc=False)


PIECES = {
    "cs_wall_2p3": lambda: spec_wall("plain"),
    "cs_wall_2p3_slit": lambda: spec_wall("slit"),
    "cs_wall_2p3_niche": lambda: spec_wall("niche"),
    "cs_wall_2G_doorway": spec_doorway,
    "cs_pillar_round": spec_pillar,
    "cs_floor_flag_2p3": lambda: spec_floor(False),
    "cs_floor_flag_2p3_cracked": lambda: spec_floor(True),
    "cs_vault_cross_2p3": spec_vault_cross,
    "cs_vault_barrel_2p3": spec_vault_barrel,
}

SOURCE_COLLECTION = "CASTLE_KIT_A_SOURCE"
PREVIEW_COLLECTION = "CASTLE_KIT_A_PREVIEW"


def _collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def _clear_collection(col):
    for o in list(col.objects):
        data = o.data if o.type == "MESH" else None
        bpy.data.objects.remove(o)
        if data is not None and data.users == 0:
            bpy.data.meshes.remove(data)


def bm_to_object(bm, name, col, mats):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(mat(m))
    me.update()
    obj = bpy.data.objects.new(name, me)
    col.objects.link(obj)
    return obj


def make_piece(name, col):
    spec = PIECES[name]()
    bm = spec["bm"]
    if spec.get("dedupe", True):
        dedupe(bm)
    if spec.get("bevel", True):
        bevel_front(bm, 0, -1e9, [])  # unused path kept for old specs (never selected)
    if spec.get("recalc", True):
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    box_uv(bm)
    obj = bm_to_object(bm, name, col, spec["mats"])
    proxies = [bm_to_object(pbm, name + suffix, col, []) for suffix, pbm in spec["proxies"]]
    return obj, proxies


def min_corner(obj):
    return (min(v[0] for v in obj.bound_box), min(v[1] for v in obj.bound_box), min(v[2] for v in obj.bound_box))


def max_corner(obj):
    return (max(v[0] for v in obj.bound_box), max(v[1] for v in obj.bound_box), max(v[2] for v in obj.bound_box))


def build_all():
    """Build every owner A piece at the origin (source collection). Returns a report list."""
    mats_ready = all(bpy.data.materials.get(n) for n in list(MAT_SLOTS) + ["castle_soot"])
    if not mats_ready:
        build_textures_and_materials()
    col = _collection(SOURCE_COLLECTION)
    _clear_collection(col)
    report = []
    for name in PIECES:
        obj, proxies = make_piece(name, col)
        dims = obj.dimensions
        report.append(dict(name=name, tris=tri_count(obj),
                           proxy_tris=[tri_count(p) for p in proxies],
                           dims=(round(dims.x, 3), round(dims.y, 3), round(dims.z, 3)),
                           bbox_min=tuple(round(v, 3) for v in min_corner(obj)),
                           bbox_max=tuple(round(v, 3) for v in max_corner(obj))))
    return report


def _export_selected(path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                                  export_yup=True, export_image_format="JPEG")
    except (TypeError, RuntimeError):
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True)


def export_all(names=None):
    """Export each owner A piece (visible + proxies) to assets/models/castle_kit/<name>.glb."""
    col = _collection(SOURCE_COLLECTION)
    out = []
    for name in (names or list(PIECES)):
        vis = bpy.data.objects.get(name)
        if vis is None:
            raise RuntimeError(f"{name} not built: run build_all() first")
        group = [vis] + [o for o in col.objects if o.name.startswith(name + "-")]
        bpy.ops.object.select_all(action="DESELECT")
        for o in group:
            o.select_set(True)
        bpy.context.view_layer.objects.active = vis
        path = os.path.join(OUT_DIR, name + ".glb")
        _export_selected(path)
        out.append((name, path, os.path.getsize(path) if os.path.exists(path) else -1))
    return out


def save_source_copy():
    """Save a copy of the session (the open file's path is not changed)."""
    os.makedirs(SRC_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=SOURCE_BLEND, copy=True)
    return SOURCE_BLEND


# ---------------------------------------------------------------- previews (copies, not exported)


def _preview_copy(src_name, prev_name, col, loc=(0, 0, 0), rot_deg=0.0):
    src = bpy.data.objects[src_name]
    o = src.copy()
    o.name = prev_name
    o.data = src.data
    col.objects.link(o)
    o.location = (loc[0], loc[1], loc[2] if len(loc) > 2 else 0.0)
    o.rotation_euler = (0, 0, math.radians(rot_deg))
    return o


def build_previews():
    """Row of single pieces, a 3x3 room, and a 4-cell corridor (copies, not exported)."""
    col = _collection(PREVIEW_COLLECTION)
    _clear_collection(col)
    for i, name in enumerate(PIECES):
        _preview_copy(name, "prev_" + name, col, loc=(i * 6.0, -9.0, 0))
    for i in range(3):
        for j in range(3):
            _preview_copy("cs_floor_flag_2p3", f"prev_room_floor_{i}{j}", col, loc=(i * G, j * G))
            _preview_copy("cs_vault_cross_2p3", f"prev_room_vault_{i}{j}", col, loc=(i * G, j * G))
    for i in range(3):
        _preview_copy("cs_wall_2p3", f"prev_room_s_{i}", col, loc=(i * G, 0))
        _preview_copy("cs_wall_2p3", f"prev_room_n_{i}", col, loc=((i + 1) * G, 3 * G), rot_deg=180)
    for j in range(3):
        _preview_copy("cs_wall_2p3", f"prev_room_w_{j}", col, loc=(0, (j + 1) * G), rot_deg=-90)
        _preview_copy("cs_wall_2p3", f"prev_room_e_{j}", col, loc=(3 * G, j * G), rot_deg=90)
    _preview_copy("cs_pillar_round", "prev_room_pillar", col, loc=(G, G))
    for i in range(4):
        _preview_copy("cs_floor_flag_2p3", f"prev_corr_f0_{i}", col, loc=(i * G, 20.0))
        _preview_copy("cs_floor_flag_2p3", f"prev_corr_f1_{i}", col, loc=(i * G, G + 20.0))
        _preview_copy("cs_vault_barrel_2p3", f"prev_corr_v_{i}", col, loc=(i * G, 20.0))
        _preview_copy("cs_wall_2p3", f"prev_corr_s_{i}", col, loc=(i * G, 20.0))
        _preview_copy("cs_wall_2p3", f"prev_corr_n_{i}", col, loc=((i + 1) * G, 20.0 + 2 * G), rot_deg=180)
    _preview_copy("cs_wall_2G_doorway", "prev_corr_door", col, loc=(0, 20.0 + 2 * G + 3.0))
    return [o.name for o in col.objects]
