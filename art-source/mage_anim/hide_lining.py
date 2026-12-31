"""Stops the robe's inner lining from poking through the outside when she moves. Runs inside Blender.

    g = {}; exec(open(".../hide_lining.py").read(), g); g["fix"]()

Hides the parts of the lining listed in hidden_faces.json (made by solve_lining.py). Nothing is deleted:
the faces are marked in the attribute "hide_lining" and the modifier "Hide deep lining" leaves them out,
so it can be switched off.
"""
import heapq
import json
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROBE, MARK, MOD = "white robe 3d model", "hide_lining", "Hide deep lining"
LIST = "/var/home/ps5/Desktop/testing/art-source/mage_anim/hidden_faces.json"
THICK = .035                            # the two layers are never further apart than this
BAND = dict(cape=.0, skirt=.05, cuff=.15, neck=.015)


def to_segment(p, a, b):
    d = b - a
    t = np.clip(((p - a) @ d) / (d @ d), 0, 1)
    return a + t[:, None] * d


def lining(o, rig):
    """Per face: True where it faces the body and has the outer layer right behind it."""
    me = o.data
    co = np.array([v.co for v in me.vertices])
    polys = [tuple(p.vertices) for p in me.polygons]
    c, n = np.array([p.center for p in me.polygons]), np.array([p.normal for p in me.polygons])
    b = rig.data.bones
    h = lambda k: np.array(b[k].head_local)
    seg = [(h("DEF-hips") * (1, 1, 0), np.array(b["DEF-head"].head_local))]
    seg += [(h(f"DEF-upper_arm.{s}"), np.array(b[f"DEF-hand.{s}"].tail_local) + np.array((.2 if s == "L" else -.2, 0, 0))) for s in "LR"]
    near = np.stack([to_segment(c, *s) for s in seg])
    out = c - near[np.argmin(np.linalg.norm(near - c, axis=2), axis=0), np.arange(len(c))]
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-6)
    # the hanging cape is judged from a point in front of her
    cape = o.vertex_groups["part_cape"].index
    hang = np.array([any(g.group == cape and g.weight > .5 for g in me.vertices[p[0]].groups) for p in polys]) & (c[:, 2] < 1.25)
    away = np.stack([c[:, 0] * .35, c[:, 1] + .25, 0 * c[:, 2]], 1)
    out[hang] = (away / np.linalg.norm(away, axis=1, keepdims=True))[hang]
    facing = (n * out).sum(1)
    tree = BVHTree.FromPolygons([Vector(p) for p in co], polys)
    inner = np.zeros(len(polys), bool)
    for i in range(len(polys)):
        k = tree.ray_cast(Vector(c[i] - n[i] * .0003), Vector(-n[i]), THICK)
        inner[i] = facing[i] < -.05 and (hang[i] or (k[0] is not None and np.dot(k[1], n[i]) < -.2))
    # iron out single odd faces
    e2f = defaultdict(list)
    for i, p in enumerate(me.polygons):
        for k in p.edge_keys:
            e2f[k].append(i)
    nb = defaultdict(list)
    for f in e2f.values():
        for i in f:
            nb[i] += [j for j in f if j != i]
    for _ in range(4):
        vote = np.array([(inner[nb[i]].mean() if nb[i] else inner[i]) for i in range(len(polys))])
        inner = np.where(vote > .67, True, np.where(vote < .33, False, inner))
    return co, polys, inner


def deep(o, rig, band=BAND):
    """Per face: is it lining, and is it lining further from an edge than the band?"""
    me = o.data
    co, polys, inner = lining(o, rig)
    part = {g.index: g.name for g in o.vertex_groups if g.name.startswith("part_")}
    kind = [next((part[g.group] for g in v.groups if g.group in part and g.weight > .5), "") for v in me.vertices]
    is_in, is_out = np.zeros(len(co), bool), np.zeros(len(co), bool)
    for p, k in zip(polys, inner):
        for i in p:
            (is_in if k else is_out)[i] = True
    near = defaultdict(list)
    for e in me.edges:
        a, b = e.vertices
        d = float(np.linalg.norm(co[a] - co[b]))
        near[a].append((b, d))
        near[b].append((a, d))
    # walk along the lining from the edges where it meets the outside
    dist = np.full(len(co), 9.)
    heap = [(0., int(i)) for i in np.nonzero(is_in & is_out)[0]]
    for _, i in heap:
        dist[i] = 0
    while heap:
        d, i = heapq.heappop(heap)
        if d > dist[i]:
            continue
        for j, w in near[i]:
            if is_in[j] and d + w < dist[j]:
                dist[j] = d + w
                heapq.heappush(heap, (d + w, j))
    width = [band["cape"] if k == "part_cape" else band["skirt"] if k == "part_skirt" else band["cuff"] if abs(p[0]) > .33 else band["neck"] for k, p in zip(kind, co)]
    far = dist > np.array(width)
    belt = np.array([k == "part_belt" for k in kind])
    return inner, np.array([k and far[list(p)].any() and not belt[p[0]] for p, k in zip(polys, inner)])


def feet(room=.036, toes=.6, gap=.015, quality=8):
    """Makes the invisible collision body thicker around the feet, so toes and heels push the hem instead of piercing it."""
    o = bpy.data.objects["Cloth_BodyCollider"]
    g = o.vertex_groups.get("feet_room") or o.vertex_groups.new(name="feet_room")
    for v in o.data.vertices:
        w = float(np.clip((.20 - v.co.z) / .08, 0, 1))
        g.add([v.index], w * (1 - toes + toes * float(np.clip((.0 - v.co.y) / .08, 0, 1))), "REPLACE")
    m = o.modifiers.get("Room for feet") or o.modifiers.new("Room for feet", "DISPLACE")
    m.vertex_group, m.strength, m.mid_level, m.direction = g.name, room, 0., "NORMAL"
    o.modifiers.move(o.modifiers.find(m.name), o.modifiers.find("Collision") if o.modifiers.find(m.name) > o.modifiers.find("Collision") else o.modifiers.find(m.name))
    c = next(k for k in bpy.data.objects["Cloth_Skirt"].modifiers if k.type == "CLOTH").collision_settings
    c.distance_min, c.collision_quality = gap, quality
    return [k.name for k in o.modifiers]


def fix(faces=None):
    print("collision body", feet())
    o = bpy.data.objects[ROBE]
    if "Lining sits deeper" in o.modifiers:              # an idea that did not work out
        o.modifiers.remove(o.modifiers["Lining sits deeper"])
    if "lining_push" in o.data.attributes:
        o.data.attributes.remove(o.data.attributes["lining_push"])
    me = o.data
    faces = json.load(open(LIST)) if faces is None else faces
    at = me.attributes.get(MARK) or me.attributes.new(MARK, "BOOLEAN", "FACE")
    on = np.zeros(len(me.polygons), bool)
    on[faces] = True
    at.data.foreach_set("value", on)
    me.update()
    t = bpy.data.node_groups.get(MOD)
    if not t:
        t = bpy.data.node_groups.new(MOD, "GeometryNodeTree")
        t.is_modifier = True
        t.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        t.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        a, d, n, z = (t.nodes.new(k) for k in ("NodeGroupInput", "GeometryNodeDeleteGeometry", "GeometryNodeInputNamedAttribute", "NodeGroupOutput"))
        for i, k in enumerate((a, n, d, z)):
            k.location = (i * 220, 0)
        d.domain, d.mode = "FACE", "ALL"
        n.data_type = "BOOLEAN"
        n.inputs["Name"].default_value = MARK
        t.links.new(a.outputs[0], d.inputs["Geometry"])
        t.links.new(next(s for s in n.outputs if s.enabled and s.name == "Attribute"), d.inputs["Selection"])
        t.links.new(d.outputs[0], z.inputs[0])
    m = o.modifiers.get(MOD) or o.modifiers.new(MOD, "NODES")
    m.node_group = t
    tri = np.array([len(p.vertices) - 2 for p in me.polygons])
    return dict(hidden_faces=int(on.sum()), triangles_hidden=int(tri[on].sum()), triangles_left=int(tri[~on].sum()))
