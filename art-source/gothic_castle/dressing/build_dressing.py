"""Builds the castle-kit dressing props and markers.

Run: blender -b --factory-startup --python <abs path to this file>
Writes assets/models/castle_kit/{prop_,marker_}*.glb and dressing.blend beside this file.
Blender is Z up; glTF export converts to Y up. Blender -Y becomes glTF +Z (away from the wall).
"""
import bpy
import bmesh
import math
import os
import random
import zlib
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(REPO, "assets", "models", "castle_kit")

# name -> (sRGB hex, roughness, metallic)
MATS = {
    "castle_trim": ("6f6871", 0.9, 0.0),
    "castle_metal": ("46424a", 0.85, 0.0),
    "castle_cloth": ("7c1a27", 0.95, 0.0),
    "castle_moss": ("4c5a34", 0.95, 0.0),
    "castle_soot": ("171314", 0.95, 0.0),
}
BONE_HEX = "b3a58c"
TRIM, METAL, CLOTH, MOSS, SOOT = MATS


def lin(hexs):
    def f(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return tuple(f(int(hexs[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1.0,)


def material(slot, hexs=None, blend=False):
    """A material named exactly `slot`; COLOR_0 multiplies its base colour."""
    base, rough, metal = MATS[slot]
    m = bpy.data.materials.new(slot)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    att = nt.nodes.new("ShaderNodeVertexColor")
    att.layer_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    mix.inputs[6].default_value = lin(hexs or base)
    nt.links.new(att.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    if blend:
        nt.links.new(att.outputs["Alpha"], bsdf.inputs["Alpha"])
        m.surface_render_method = "BLENDED"
    m.use_backface_culling = slot != CLOTH  # KIT: cloth is double-sided
    return m


class Prop:
    def __init__(self, name, ao=0.0, bone=False, blend=False):
        self.name, self.ao, self.bone, self.blend = name, ao, bone, blend
        self.v, self.f, self.fm, self.col = [], [], [], []
        self.slots = []
        self.rng = random.Random(zlib.crc32(name.encode()))

    def slot(self, s):
        if s not in self.slots:
            self.slots.append(s)
        return self.slots.index(s)

    def add(self, verts, faces, mat, tint=None, alphas=None):
        n = len(self.v)
        t = tint if tint is not None else self.rng.uniform(0.82, 1.0)
        self.v += [Vector(v) for v in verts]
        self.col += [(t, t, t, 1.0 if alphas is None else alphas[i]) for i in range(len(verts))]
        self.f += [[i + n for i in f] for f in faces]
        self.fm += [self.slot(mat)] * len(faces)

    def add_bm(self, bm, mat, xf=None, tint=None):
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        xf = xf or Matrix()
        self.add([xf @ v.co for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces], mat, tint)
        bm.free()

    # ---- primitives -------------------------------------------------------
    def stone(self, pos, size, rot=(0, 0, 0), mat=TRIM, jitter=0.13, bevel=0.2, seg=2, tint=None):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector([v.co[i] * size[i] * (1 + self.rng.uniform(-jitter, jitter) * 2) for i in range(3)])
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(size) * bevel, segments=seg, profile=0.5,
                        affect="EDGES", clamp_overlap=True)
        eu = Matrix.Rotation(rot[2], 4, "Z") @ Matrix.Rotation(rot[1], 4, "Y") @ Matrix.Rotation(rot[0], 4, "X")
        self.add_bm(bm, mat, Matrix.Translation(pos) @ eu, tint)

    def blob(self, pos, scale, mat, sub=2, rough=0.25, tint=None, flat_bottom=None):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        off = Vector((self.rng.random() * 9, self.rng.random() * 9, self.rng.random() * 9))
        for v in bm.verts:
            v.co *= 1 + rough * noise.noise(v.co * 1.7 + off)
            v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
            if flat_bottom is not None:
                v.co.z = max(v.co.z, flat_bottom)
        self.add_bm(bm, mat, Matrix.Translation(pos), tint)

    def tube(self, pts, radii, mat, sides=8, tint=None):
        """Capped tube along a polyline with a radius per point."""
        pts = [Vector(p) for p in pts]
        verts, faces = [], []
        ref = None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if ref is None:
                ref = d.orthogonal().normalized()
            ref = (ref - d * ref.dot(d)).normalized()
            side = d.cross(ref)
            for k in range(sides):
                a = math.tau * k / sides
                verts.append(p + (ref * math.cos(a) + side * math.sin(a)) * radii[i])
        for i in range(len(pts) - 1):
            for k in range(sides):
                a, b = i * sides + k, i * sides + (k + 1) % sides
                faces.append([a, b, b + sides, a + sides])
        faces.append(list(range(sides))[::-1])
        faces.append([(len(pts) - 1) * sides + k for k in range(sides)])
        self.add(verts, faces, mat, tint)

    def lathe(self, profile, mat, segs=20, pos=(0, 0, 0), tint=None, sharp=True):
        """Revolve (radius, z) pairs, listed bottom-outside to top to inside."""
        bm = bmesh.new()
        rings = []
        for r, z in profile:
            if r < 1e-5:
                rings.append([bm.verts.new((0, 0, z))])
            else:
                rings.append([bm.verts.new((r * math.cos(math.tau * k / segs), r * math.sin(math.tau * k / segs), z))
                              for k in range(segs)])
        for a, b in zip(rings, rings[1:]):
            for k in range(segs):
                j = (k + 1) % segs
                q = [a[0] if len(a) == 1 else a[k], a[0] if len(a) == 1 else a[j],
                     b[0] if len(b) == 1 else b[j], b[0] if len(b) == 1 else b[k]]
                q = list(dict.fromkeys(q))
                if len(q) > 2:
                    bm.faces.new(q)
        self.add_bm(bm, mat, Matrix.Translation(pos), tint)

    def link(self, center, direction, roll, length=0.2, width=0.13, thick=0.028, seg=12, sides=6, tint=None):
        """One stadium-shaped chain link whose long axis follows `direction`."""
        d = Vector(direction).normalized()
        x = d.orthogonal().normalized()
        x = Matrix.Rotation(roll, 3, d) @ x
        y = d.cross(x)
        r = width / 2 - thick
        straight = max(length / 2 - width / 2, 0)
        path = []
        for i in range(seg):
            a = math.tau * (i + 0.5) / seg
            c, s = math.cos(a), math.sin(a)
            path.append(Vector(center) + x * (r * c) + d * (r * s + (straight if s > 0 else -straight)))
        verts, faces = [], []
        for i, p in enumerate(path):
            t = (path[(i + 1) % seg] - path[i - 1]).normalized()
            n = y.cross(t)
            for k in range(sides):
                a = math.tau * k / sides
                verts.append(p + (n * math.cos(a) + y * math.sin(a)) * thick)
        for i in range(seg):
            for k in range(sides):
                a, b = i * sides + k, i * sides + (k + 1) % sides
                c, e = ((i + 1) % seg) * sides + (k + 1) % sides, ((i + 1) % seg) * sides + k
                faces.append([a, b, c, e])
        bm = bmesh.new()
        vs = [bm.verts.new(v) for v in verts]
        for f in faces:
            bm.faces.new([vs[i] for i in f])
        self.add_bm(bm, METAL, None, tint)

    def chain(self, path_fn, n, **kw):
        roll0 = self.rng.uniform(0, 3)
        for i in range(n):
            p0, p1 = path_fn(i / n), path_fn((i + 1) / n)
            self.link((p0 + p1) / 2, p1 - p0, roll0 + (i % 2) * math.pi / 2,
                      length=(p1 - p0).length + 0.075, **kw)

    # ---- output -----------------------------------------------------------
    def build(self):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for s in self.slots:
            hexs = BONE_HEX if (self.bone and s == TRIM) else None
            m = material(s, hexs, self.blend)
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.fm)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.set_sharp_from_angle(angle=math.radians(48))
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for i, c in enumerate(self.col):
            k = 1.0
            if self.ao:
                k = 0.62 + 0.38 * min(max(self.v[i].z / self.ao, 0), 1)
            ca.data[i].color = (c[0] * k, c[1] * k, c[2] * k, c[3])
        me.update()
        # World-scale box UVs in metres / 2.3 m tile (KIT section 7).
        uv = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            ax = max(range(3), key=lambda k: abs(poly.normal[k]))
            a, b = [(1, 2), (0, 2), (0, 1)][ax]
            for li in poly.loop_indices:
                co = me.vertices[me.loops[li].vertex_index].co
                uv.data[li].uv = (co[a] / 2.3, co[b] / 2.3)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


# ---------------------------------------------------------------- props ----
def rubble(name, spec, pebbles):
    p = Prop(name, ao=0.22)
    r = p.rng
    for x, y, sx, sy, sz, z in spec:
        p.stone((x, y, z + sz * 0.42), (sx, sy, sz), (r.uniform(-.22, .22), r.uniform(-.22, .22), r.uniform(0, 3)))
    for _ in range(pebbles):
        a, d = r.uniform(0, math.tau), r.uniform(.3, 1.0)
        sx = max(s[0] for s in spec)
        ex = max(abs(s[0]) for s in spec) + sx * .5
        ey = max(abs(s[1]) for s in spec) + .2
        s = r.uniform(.07, .13)
        p.stone((math.cos(a) * d * ex, math.sin(a) * d * ey, s * .3), (s * 1.2, s, s * .8),
                (r.uniform(-.4, .4), r.uniform(-.4, .4), r.uniform(0, 3)), seg=1, bevel=.26)
    lo = min(v.z for v in p.v)
    for v in p.v:
        v.z = max(v.z - min(lo, 0) * 0, 0.0)
    return p


def chunk(name, size, extra):
    p = Prop(name, ao=size[2])
    p.stone((0, 0, size[2] * .45), size, (.08, -.06, .3), seg=2 if extra < 2 else 1)
    for i in range(extra):
        s = size[0] * .32
        p.stone((size[0] * (.6 if i == 0 else -.55), size[1] * (-.35 if i == 0 else .45), s * .3),
                (s * 1.2, s, s * .75), (.2, .1, 1.1 * i), seg=1, bevel=.26)
    ground(p)
    return p


def moss_floor(name, radius, n):
    p = Prop(name)
    r = p.rng
    p.blob((0, 0, 0), (radius * .75, radius * .6, .035), MOSS, sub=3, rough=.55, flat_bottom=0.0, tint=.8)
    for i in range(n):
        a, d = i * 2.4 + r.uniform(-.3, .3), radius * math.sqrt((i + .5) / n) * r.uniform(.8, 1.05)
        s = r.uniform(.07, .15) * (1.2 - d / radius * .5)
        p.blob((d * math.cos(a), d * math.sin(a) * .8, .004), (s * 1.3, s, s * .42), MOSS, sub=2, rough=.35,
               flat_bottom=0.0)
    keep = [i for i, f in enumerate(p.f) if max(p.v[k].z for k in f) > .0045]
    p.f, p.fm = [p.f[i] for i in keep], [p.fm[i] for i in keep]
    used = sorted({k for f in p.f for k in f})
    new = {k: n for n, k in enumerate(used)}
    p.v, p.col = [p.v[k] for k in used], [p.col[k] for k in used]
    p.f = [[new[k] for k in f] for f in p.f]
    return p


def moss_wall(name):
    """Drape hanging from a ledge: origin at top centre on the wall plane."""
    p = Prop(name)
    r = p.rng
    for i in range(9):
        x = -.72 + i * .18 + r.uniform(-.05, .05)
        p.blob((x, -.025, -.04), (.15, .06, .09), MOSS, sub=2, rough=.4)
        if i % 2 == 0 or r.random() < .4:
            ln = r.uniform(.25, .75)
            pts = [(x + .03 * math.sin(k * 1.9 + i), -.022, -.05 - ln * k / 5) for k in range(6)]
            p.tube(pts, [.05, .044, .04, .034, .026, .012], MOSS, sides=6)
            p.blob((pts[3][0] + .035, -.025, pts[3][2]), (.06, .03, .075), MOSS, sub=1)
    for v in p.v:
        v.y = min(v.y, 0.0)
    return p


def soot(name, rx, ry, wall=False):
    """Soft-edged scorch; vertex alpha fades the rim."""
    p = Prop(name, blend=True)
    segs, rings = 32, 9
    off = Vector((p.rng.random() * 7, p.rng.random() * 7, 0))
    verts, alphas, faces = [], [], []
    verts.append((0, 0, 0))
    alphas.append(.88)
    for j in range(1, rings + 1):
        t = j / rings
        for k in range(segs):
            a = math.tau * k / segs
            c, s = math.cos(a), math.sin(a)
            w = 1 + .38 * noise.noise(Vector((c * 1.8, s * 1.8, 0)) + off) * t
            verts.append((c * rx * t * w, s * ry * t * w, 0))
            n = noise.noise(Vector((c * t * 4, s * t * 4, 1.3)) + off)
            alphas.append(max(0, min(.92, (1 - t ** 1.6) * (.88 + .5 * n))) if j < rings else 0.0)
    for k in range(segs):
        faces.append([0, 1 + k, 1 + (k + 1) % segs])
    for j in range(rings - 1):
        for k in range(segs):
            a, b = 1 + j * segs + k, 1 + j * segs + (k + 1) % segs
            faces.append([a, a + segs, b + segs, b])
    if wall:  # XZ plane, facing -Y, stretched upward like a flame stain
        verts = [(x, -.008, (y * (1.5 if y > 0 else .55))) for x, y, _ in verts]
    else:
        verts = [(x, y, .008) for x, y, _ in verts]
    p.add(verts, faces, SOOT, tint=1.0, alphas=alphas)
    return p


def ceiling_plate(p, x=0, y=0):
    p.lathe([(0, -.07), (.09, -.065), (.13, -.03), (.14, 0), (0, 0)], METAL, segs=14, pos=(x, y, 0))


def chain_a():
    p = Prop("prop_chain_a")
    ceiling_plate(p)
    p.chain(lambda t: Vector((0, 0, -.05 - 2.1 * t)), 14, seg=10, sides=6)
    p.lathe([(0, -2.34), (.07, -2.31), (.1, -2.24), (.07, -2.17), (.03, -2.13), (0, -2.13)], METAL, segs=10)
    return p


def chain_b():
    """Swag between two mounts 2 m apart; origin midway between them."""
    p = Prop("prop_chain_b")
    for x in (-1.0, 1.0):
        ceiling_plate(p, x)
    p.chain(lambda t: Vector((-1 + 2 * t, 0, -.05 - .75 * (1 - (2 * t - 1) ** 2))), 15, seg=10, sides=6)
    return p


def chain_c():
    p = Prop("prop_chain_c")
    ceiling_plate(p)
    p.chain(lambda t: Vector((0, 0, -.05 - .9 * t)), 6, seg=12, sides=7)
    pts = [(0, 0, -.94), (0, 0, -1.13), (.03, 0, -1.23), (.11, 0, -1.27), (.17, 0, -1.21), (.175, 0, -1.11)]
    p.tube(pts, [.035, .042, .044, .04, .03, .008], METAL, sides=8)
    return p


def bone(p, a, b, rad=.033):
    a, b = Vector(a), Vector(b)
    d = b - a
    side = d.cross(Vector((0, 0, 1))).normalized()
    pts = [a, a.lerp(b, .14), a.lerp(b, .34), a.lerp(b, .66), a.lerp(b, .86), b]
    p.tube(pts, [rad * 1.25, rad * 1.1, rad * .68, rad * .68, rad * 1.1, rad * 1.25], TRIM, sides=7)
    for end in (a, b):
        for s in (-1, 1):
            p.blob(end + side * s * rad * .7, (rad * 1.05,) * 3, TRIM, sub=1, rough=.1)


def skull(p, pos, yaw, tilt=0.0):
    """Chunky skull facing -Y at yaw 0; dark sockets, no mouth detail."""
    start = len(p.v)
    p.blob((0, .015, .17), (.15, .17, .14), TRIM, sub=3, rough=.05, tint=1.0)
    p.blob((0, -.075, .075), (.1, .085, .065), TRIM, sub=2, rough=.08, tint=.95)
    for s in (-1, 1):
        p.blob((s * .098, -.075, .1), (.043, .055, .035), TRIM, sub=1, rough=0, tint=.93)
        p.blob((s * .058, -.142, .148), (.04, .02, .037), SOOT, sub=2, rough=.08, tint=1.0)
    p.blob((0, -.157, .09), (.016, .012, .024), SOOT, sub=1, rough=0, tint=1.0)
    m = Matrix.Translation(pos) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(tilt, 4, "Y")
    for i in range(start, len(p.v)):
        p.v[i] = m @ p.v[i]


def ground(p):
    lo = min(v.z for v in p.v)
    for v in p.v:
        v.z -= lo


def skull_a():
    p = Prop("prop_skull_a", ao=.14, bone=True)
    skull(p, (0, 0, 0), .2, .12)
    ground(p)
    return p


def bones_pile():
    p = Prop("prop_bones_a", ao=.14, bone=True)
    skull(p, (.05, -.05, .02), -.35, .2)
    for a, b in [((-.45, -.1, .04), (-.02, .12, .05)), ((-.3, .24, .04), (.18, .14, .06)),
                 ((.14, .2, .04), (.46, -.14, .045)), ((-.36, -.28, .035), (-.02, -.17, .09))]:
        bone(p, a, b)
    ground(p)
    return p


def bones_scatter():
    p = Prop("prop_bones_b", ao=.1, bone=True)
    for a, b in [((-.6, .1, .04), (-.2, -.05, .04)), ((-.05, .3, .035), (.22, .05, .035)),
                 ((.3, -.25, .04), (.65, -.1, .04))]:
        bone(p, a, b, .031)
    for i in range(5):  # rib cage remnant
        x = -.16 + i * .085
        k_ = 1 - abs(i - 1.6) * .13
        for side in (-1, 1):
            if (i, side) in ((4, 1), (0, -1)):
                continue
            pts = [(x + .07 * (t / 3) ** 2, -.18 + side * .17 * k_ * math.sin(t * .62),
                    .03 + .1 * k_ * math.sin(t * .9)) for t in range(5)]
            p.tube(pts, [.022, .021, .019, .016, .008], TRIM, sides=6)
    p.tube([(-.2, -.18 + .0, .025), (.22, -.18, .025)], [.028, .024], TRIM, sides=8)
    ground(p)
    return p


def banner(name, width, length, seed_holes, emblem):
    """Wall banner: origin at rod centre on the wall plane, cloth hangs down."""
    p = Prop(name)
    r = p.rng
    nx, nz = 14, 18
    teeth = [r.uniform(0, .42) for _ in range(nx + 1)]
    for i in range(0, nx + 1, 3):
        teeth[i] = r.uniform(0, .08)
    holes = set()
    for _ in range(seed_holes):
        i, j = r.randrange(2, nx - 3), r.randrange(int(nz * .55), nz - 3)
        holes |= {(i, j), (i, j + 1), (i + (j % 2), j)}

    def pos(u, v, tooth):
        x = (u - .5) * width * (1 - .05 * math.sin(v * math.pi))
        z = -v * (length - tooth * length * .45)
        fold = .034 * math.sin(u * math.tau * 2.5 + .6) * min(1, v * 3) + .012 * math.sin(v * 7 + u * 5)
        return Vector((x, -.1 - fold, z - .02))

    front = [[pos(i / nx, j / nz, teeth[i]) for i in range(nx + 1)] for j in range(nz + 1)]
    n = (nx + 1) * (nz + 1)
    verts = [v for row in front for v in row]
    verts += [v + Vector((0, .022, 0)) for v in verts]
    faces, edges = [], {}
    for j in range(nz):
        for i in range(nx):
            if (i, j) in holes:
                continue
            a = j * (nx + 1) + i
            q = [a, a + nx + 1, a + nx + 2, a + 1]
            faces.append(q)
            faces.append([k + n for k in q[::-1]])
            for e in range(4):
                edges[(q[e], q[(e + 1) % 4])] = True
    for a, b in list(edges):
        if (b, a) not in edges:
            faces.append([b, a, a + n, b + n])
    p.add(verts, faces, CLOTH, tint=1.0)
    # darker hem bands and tarnished emblem
    hem = [pos(i / nx, .1, 0) + Vector((0, -.008, 0)) for i in range(nx + 1)]
    p.tube(hem, [.022] * len(hem), METAL, sides=5, tint=1.0)
    zc = -length * .34
    front_y = -.152
    if emblem == "cross":
        p.stone((0, front_y, zc), (.075, .035, .46), mat=METAL, jitter=0, bevel=.3, seg=1)
        p.stone((0, front_y - .004, zc + .09), (.28, .035, .075), mat=METAL, jitter=0, bevel=.3, seg=1)
    else:
        for s, h in ((1.0, 0), (.45, -.012)):
            p.stone((0, front_y + h, zc), (.2 * s, .03, .2 * s), (0, math.pi / 4, 0), METAL, 0, .25, 1)
        for dz in (-.23, .23):
            p.stone((0, front_y, zc + dz), (.07, .03, .07), (0, math.pi / 4, 0), METAL, 0, .25, 1)
    half = width / 2 + .1
    p.tube([(-half, -.1, 0), (half, -.1, 0)], [.038, .038], METAL, sides=10, tint=1.0)
    for s in (-1, 1):
        p.blob((s * (half + .03), -.1, 0), (.065,) * 3, METAL, sub=2, rough=0)
        p.stone((s * (half - .07), -.045, 0), (.07, .09, .09), mat=METAL, jitter=0, seg=1)
    return p


def sconce():
    """Unlit wall torch holder; origin at back-plate centre on the wall plane."""
    p = Prop("prop_sconce_a")
    p.stone((0, -.025, 0), (.24, .05, .42), mat=METAL, jitter=0, bevel=.35, seg=2, tint=.9)
    for z in (-.14, .14):
        p.blob((0, -.055, z), (.035,) * 3, METAL, sub=2, rough=0, tint=1.0)
    p.tube([(0, -.04, -.08), (0, -.1, -.1), (0, -.16, -.04), (0, -.18, .04)], [.035, .034, .032, .032], METAL, 8)
    y = -.18
    p.lathe([(0, .02), (.05, .03), (.085, .09), (.11, .17), (.115, .2), (.088, .2), (.07, .12), (0, .1)],
            METAL, segs=14, pos=(0, y, 0), tint=1.0)
    p.tube([(0, y, -.08), (0, y, .14), (0, y, .34)], [.035, .046, .052], METAL, 10, tint=.7)  # shaft
    p.lathe([(0, .3), (.07, .32), (.092, .38), (.085, .46), (.052, .51), (0, .52)], SOOT, segs=12, pos=(0, y, 0))
    for z in (.34, .41):
        p.lathe([(.07, z - .016), (.101, z - .012), (.101, z + .012), (.07, z + .016)], CLOTH, 12, (0, y, 0), tint=.5)
    return p


def coals(p, z, radius, n):
    r = p.rng
    for i in range(n):
        a, d = i * 2.4, radius * math.sqrt((i + .4) / n)
        p.stone((d * math.cos(a), d * math.sin(a), z + r.uniform(-.015, .03)), (.11, .09, .075),
                (r.uniform(-.5, .5), r.uniform(-.5, .5), r.uniform(0, 3)), SOOT, .2, .28, 1)


def brazier_a():
    p = Prop("prop_brazier_a")
    p.lathe([(0, .76), (.14, .77), (.3, .87), (.36, .99), (.385, 1.0), (.385, 1.07), (.32, 1.07),
             (.28, .97), (.12, .89), (0, .88)], METAL, segs=20, tint=.95)
    for k in range(3):
        a = math.tau * k / 3 + .5
        c, s = math.cos(a), math.sin(a)
        rz = [(.36, .03), (.3, .13), (.17, .38), (.15, .62), (.23, .85)]
        p.tube([(c * r, s * r, z) for r, z in rz], [.045, .04, .036, .04, .045], METAL, sides=7)
        p.blob((c * .36, s * .36, .035), (.07, .07, .04), METAL, sub=1, rough=0, flat_bottom=-.035)
    p.lathe([(.14, .36), (.2, .37), (.2, .42), (.14, .43), (.14, .36)], METAL, segs=14)
    coals(p, .95, .24, 9)
    return p


def brazier_b():
    p = Prop("prop_brazier_b")
    p.lathe([(0, 0), (.34, 0), (.36, .05), (.26, .1), (.2, .2), (0, .2)], TRIM, segs=16)
    p.lathe([(0, .18), (.18, .2), (.34, .28), (.45, .4), (.48, .41), (.48, .49), (.4, .49),
             (.34, .39), (.15, .31), (0, .3)], METAL, segs=20, tint=.95)
    for k in range(8):
        a = math.tau * k / 8
        p.blob((.465 * math.cos(a), .465 * math.sin(a), .415), (.038,) * 3, METAL, sub=1, rough=0, tint=1.0)
    coals(p, .385, .31, 11)
    return p


def arc_stones(p, r_in, r_out, z, h, count, mat=TRIM, gap=.03, seg=2):
    """Ring of bevelled wedge slabs."""
    for k in range(count):
        a0 = math.tau * k / count + gap / r_out / 2
        a1 = math.tau * (k + 1) / count - gap / r_out / 2
        bm = bmesh.new()
        am = (a0 + a1) / 2
        vs = []
        for zz in (z, z + h + p.rng.uniform(-.006, .006)):
            for rr, a in ((r_in, a0), (r_out, a0), (r_out, am), (r_out, a1), (r_in, a1), (r_in, am)):
                vs.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), zz)))
        bm.faces.new(vs[0:6])
        bm.faces.new(vs[6:12])
        for i in range(6):
            j = (i + 1) % 6
            bm.faces.new((vs[i], vs[j], vs[j + 6], vs[i + 6]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.calc_face_angle(0) > .6], offset=.022,
                        segments=seg, profile=.5, affect="EDGES", clamp_overlap=True)
        p.add_bm(bm, mat)


def marker_entrance():
    """Walk-over threshold disc; the arrow points to Blender +Y (glTF -Z)."""
    p = Prop("marker_entrance_a")
    arc_stones(p, .72, 1.05, 0, .05, 10, seg=1)
    p.lathe([(.73, 0), (.73, .022), (.62, .022), (.62, 0)], METAL, segs=32)
    p.lathe([(.63, 0), (.63, .03), (.6, .038), (0, .038)], TRIM, segs=24, tint=.7)
    for y in (-.2, .14):  # two crimson chevrons
        for s in (-1, 1):
            p.stone((s * .145, y, .044 + s * .002), (.4, .12, .022), (0, 0, -s * .7), CLOTH, 0, .35, 1, tint=1.0)
    return p


def marker_objective():
    """Low walk-on dais with a crimson ring and four stubby studs."""
    p = Prop("marker_objective_a")
    arc_stones(p, .78, 1.12, 0, .055, 12, seg=1)
    p.lathe([(.8, 0), (.8, .08), (.775, .095), (.56, .095), (.54, .08), (.54, .05)], TRIM, segs=28, tint=.85)
    p.lathe([(.55, .05), (.55, .082), (.43, .082), (.43, .05)], CLOTH, segs=28, tint=1.0)
    p.lathe([(.44, .05), (.44, .095), (.415, .11), (0, .11)], TRIM, segs=24, tint=.72)
    p.stone((0, 0, .115), (.3, .3, .03), (0, 0, math.pi / 4), METAL, 0, .4, 1)
    p.stone((0, 0, .132), (.14, .14, .028), (0, 0, math.pi / 4), CLOTH, 0, .4, 1, tint=1.0)
    for k in range(4):
        a = math.pi / 4 + math.pi / 2 * k
        c, s = math.cos(a), math.sin(a)
        p.stone((.67 * c, .67 * s, .12), (.13, .13, .06), (0, 0, a), METAL, 0, .3, 1)
    return p


def build_all():
    return [
        chunk("prop_rubble_chunk_a", (.34, .28, .22), 1),
        chunk("prop_rubble_chunk_b", (.24, .2, .16), 2),
        chunk("prop_rubble_chunk_c", (.46, .3, .18), 0),
        rubble("prop_rubble_a", [(0, 0, .34, .3, .24, 0), (.3, .08, .24, .2, .17, 0), (-.25, -.14, .2, .22, .15, 0),
                                 (.04, -.27, .17, .14, .12, 0), (-.2, .22, .22, .18, .14, 0)], 6),
        rubble("prop_rubble_b", [(0, 0, .5, .4, .3, 0), (.44, -.05, .34, .3, .23, 0), (-.42, .08, .36, .32, .22, 0),
                                 (.12, -.34, .28, .24, .17, 0), (-.18, -.3, .2, .2, .14, 0),
                                 (.08, .06, .3, .26, .17, .23), (.24, .32, .26, .22, .16, 0)], 8),
        rubble("prop_rubble_c", [(-.85, .04, .3, .28, .2, 0), (-.5, -.02, .42, .34, .28, 0), (-.05, .06, .48, .36, .32, 0),
                                 (.42, 0, .38, .34, .24, 0), (.8, .05, .28, .26, .17, 0), (-.28, -.24, .24, .2, .14, 0),
                                 (.22, -.25, .2, .18, .12, 0), (-.3, .08, .28, .24, .16, .22)], 9),
        moss_floor("prop_moss_floor_a", .48, 13),
        moss_floor("prop_moss_floor_b", .8, 20),
        moss_wall("prop_moss_wall_a"),
        soot("prop_soot_floor_a", .75, .65),
        soot("prop_soot_wall_a", .5, .55, wall=True),
        chain_a(), chain_b(), chain_c(),
        skull_a(), bones_pile(), bones_scatter(),
        banner("prop_banner_a", .9, 2.4, 3, "cross"),
        banner("prop_banner_b", .72, 1.7, 2, "diamond"),
        sconce(), brazier_a(), brazier_b(),
        marker_entrance(), marker_objective(),
    ]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(OUT, exist_ok=True)
    x = 0.0
    bad = []
    for i, p in enumerate(build_all()):
        ob = p.build()
        tris = sum(len(f.vertices) - 2 for f in ob.data.polygons)
        lo = [min(v.co[k] for v in ob.data.vertices) for k in range(3)]
        hi = [max(v.co[k] for v in ob.data.vertices) for k in range(3)]
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, p.name + ".glb"), export_format="GLB",
                                  use_selection=True, export_yup=True, export_apply=True,
                                  export_vertex_color="ACTIVE", export_all_vertex_colors=False,
                                  export_animations=False)
        lim = (50, 300) if "chunk" in p.name else (500, 2000)
        if not lim[0] <= tris <= lim[1]:
            bad.append((p.name, tris))
        # glTF axes: X, Y = Blender Z, Z = -Blender Y
        print("ROW|%s|%d|%.2f x %.2f x %.2f|%.2f..%.2f|%.2f..%.2f|%s" % (
            p.name, tris, hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1], lo[2], hi[2], -hi[1], -lo[1],
            ",".join(p.slots)))
        # Spread out in the saved source only (export already happened).
        ob.location = ((i % 6) * 3.0, -(i // 6) * 3.5, 0)
        for m in ob.data.materials:  # keep exact slot names for the next export
            m.name = p.name + "__tmp"
    # restore slot names in the source file (Blender suffixes duplicates)
    shared = {}
    for ob in bpy.context.scene.collection.objects:
        for n, m in enumerate(ob.data.materials):
            nt = m.node_tree
            mix = next(nd for nd in nt.nodes if nd.type == "MIX")
            bsdf = next(nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED")
            key = (round(mix.inputs[6].default_value[0], 5), round(bsdf.inputs["Roughness"].default_value, 3),
                   bsdf.inputs["Alpha"].is_linked)
            ob.data.materials[n] = shared.setdefault(key, m)
    for (_, rough, blend), m in shared.items():
        m.name = next(k for k, v in MATS.items() if abs(v[1] - rough) < 1e-3)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "dressing.blend"), compress=True)
    print("OUT_OF_BUDGET", bad)


main()
