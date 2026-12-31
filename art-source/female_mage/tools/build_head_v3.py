"""Female mage head v3, anime proportions with the side profile taken from references/female_mage/ref/.

Edge flow: references/female_mage/topology_head.webp. Shapes: front_color.webp and
side_2_color.webp, measured from the chin at 4.2 sheet pixels per art pixel.

Authoring space is reference pixels: x = px-432 (character's left), y = py (down),
d = depth towards the viewer. The right half is mirrored by a modifier.
Run inside Blender: exec(compile(open(p).read(), p, "exec"), {"__name__": "__main__"})
"""
import math
import bpy
import bmesh
import numpy as np

TOOLS = "/var/home/ps5/Desktop/testing/art-source/female_mage/tools/"

CX = 432.0
S = 0.298 / 691.0      # metres per reference pixel (skull top to chin = 0.298 m)
CHIN_PY, CHIN_Z = 843.0, 1.30


def world(p):
    return (p[0] * S, -p[2] * S, CHIN_Z + (CHIN_PY - p[1]) * S)


def table(pairs, sqrt_top=False):
    ys = np.array([a for a, _ in pairs], float)
    vs = np.array([b for _, b in pairs], float)
    f = (lambda y: np.sqrt(np.maximum(np.asarray(y, float) - 151.0, 0))) if sqrt_top else (lambda y: y)
    return lambda y: float(np.interp(f(y), f(ys), vs))


# ---------------------------------------------------------------- base head volume
W = table([(151, 0), (155, 47), (167, 92), (188, 138), (215, 175), (252, 208), (297, 232), (345, 247),
           (400, 253.5), (430, 254), (460, 252), (500, 248), (530, 243), (560, 239), (600, 233), (640, 226),
           (679, 214), (700, 206), (721, 196), (740, 182), (763, 160), (785, 131), (803, 103), (814, 86),
           (820, 71), (828, 52), (836, 27), (841, 11), (844, 5)], True)
DC = table([(151, -20), (400, -20), (560, -12), (640, 5), (680, 25), (700, 45), (740, 72), (768, 106),
            (803, 155), (820, 176), (830, 190), (841, 206), (844, 208)])
# centre profile: nose tip leads, then the face slants back to the chin
FRONT = table([(151, -20), (155, 50), (165, 95), (189, 150), (224, 198), (268, 232), (320, 254), (373, 266),
               (421, 268), (457, 264.5), (500, 259), (540, 255), (600, 254), (650, 256), (690, 260), (720, 258),
               (745, 252), (770, 243.5), (793, 240.5), (812, 236.5), (828, 228), (838, 217), (844, 207)], True)
BACK = table([(151, -20), (155, -78), (165, -118), (190, -170), (224, -212), (268, -251), (320, -282), (373, -299),
              (421, -306), (470, -306), (520, -299), (570, -285), (620, -262), (660, -236), (690, -212),
              (720, -186), (760, -165)], True)
QF, QB = 2.0, 2.1
PXF = table([(150, 2.6), (420, 2.6), (510, 3.1), (720, 3.1), (800, 2.6), (844, 2.6)])   # flatter-fronted anime face


def depth(x, y):
    r = min(abs(x) / max(W(y), 1e-3), 0.995)
    return DC(y) + (FRONT(y) - DC(y)) * (1 - r ** PXF(y)) ** (1 / QF)


def implicit(x, y, d):
    if y <= 151.01:
        return 9.0
    dc = DC(y)
    f = d >= dc
    D = (FRONT(y) - dc) if f else (dc - BACK(y))
    return (abs(x) / W(y)) ** (PXF(y) if f else 2.2) + (abs(d - dc) / D) ** (QF if f else QB) - 1


C0 = np.array([0.0, 430.0, -15.0])


def project(p):
    v = np.asarray(p, float) - C0
    lo, hi = 0.0, 3.0
    for _ in range(40):
        m = (lo + hi) / 2
        if implicit(*(C0 + v * m)) > 0:
            hi = m
        else:
            lo = m
    return C0 + v * lo


def side_x(y, d):
    dc = DC(y)
    D = (FRONT(y) - dc) if d >= dc else (dc - BACK(y))
    return W(y) * (1 - min(abs(d - dc) / D, 1) ** (QF if d >= dc else QB)) ** (1 / (PXF(y) if d >= dc else 2.2))


# ---------------------------------------------------------------- mesh containers
P, F = {}, []


def put(k, x, y, d):
    P[k] = np.array([x, y, d], float)
    return k


def quad(*k):
    F.append(k)


def strip(a, b, closed=False):
    n = len(a)
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        quad(a[i], a[j], b[j], b[i])


def gauss(x, y, cx, cy, sx, sy):
    return math.exp(-((x - cx) / sx) ** 2 - ((y - cy) / sy) ** 2)


def face_depth(x, y):
    d = depth(x, y)
    d += 4 * gauss(x, y, 120, 695, 55, 45)      # cheek apple
    d += 2 * gauss(x, y, 95, 446, 60, 14)       # brow ridge
    d -= 13 * gauss(x, y, 66, 555, 28, 62)      # inner socket: sets the eye back from the profile
    d -= 3 * gauss(x, y, 0, 770, 34, 8)         # hollow under the lower lip
    return d


# ---------------------------------------------------------------- eye
# shallow shell (big radius, pivot near the midline): keeps a tall anime eye flush with the face
EYE_C, EYE_R = np.array([65.0, 573.0, 61.0]), 170.0
IRIS_C, IRIS_AB = (132.0, 573.0), (40.0, 57.0)
ab = lambda pts: [(x + CX, y) for x, y in pts]


def ball(x, y, off=0.0):
    r = EYE_R + off
    return EYE_C[2] + math.sqrt(max(r * r - (x - EYE_C[0]) ** 2 - (y - EYE_C[1]) ** 2, 100))


E = [None] * 6
E[0] = ab([(80, 580), (81, 560), (86, 542), (95, 528), (109, 518), (126, 514), (143, 515), (160, 521), (177, 532),
           (191, 548), (201, 570), (199, 585), (193, 599), (182, 613), (166, 624), (148, 630), (129, 632), (111, 628),
           (96, 617), (85, 600)])
E[5] = ab([(38, 582), (37, 556), (39, 528), (46, 498), (60, 464), (94, 447), (130, 440), (163, 442), (193, 454),
           (211, 484), (220, 546), (219, 583), (212, 612), (198, 636), (174, 653), (146, 662), (114, 662), (86, 655),
           (62, 638), (45, 612)])
NK = 20
mix = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
E[3] = [mix(a, b, .5) for a, b in zip(E[0], E[5])]
E[4] = [mix(a, b, .75) for a, b in zip(E[0], E[5])]
E[1] = [mix(a, b, .2) for a, b in zip(E[0], E[3])]
E[2] = [mix(a, b, .62 if 2 <= k <= 9 else .52) for k, (a, b) in enumerate(zip(E[0], E[3]))]
inner_d = {0: 245, 1: 245, 2: 247.5, 3: 253.5, 19: 245.5}
for k in range(NK):
    up = 1 <= k <= 9
    for r in range(6):
        x, y = E[r][k][0] - CX, E[r][k][1]
        fd = face_depth(x, y)
        if r == 0:
            d = ball(x, y, 2)
        elif r == 1:
            d = ball(x, y, 8 if up else 6)
        elif r == 2:                             # upper crease is tucked in, lower lid stays soft
            d = 0.6 * ball(x, y, 3 if up else 5) + 0.4 * fd
        elif r == 3:
            d = 0.3 * ball(x, y, 9 if up else 4) + 0.7 * fd
        elif r == 4:
            d = fd
        else:
            d = inner_d.get(k, fd)
        put(("E", r, k), x, y, d)
    # wall of the lid going back over the eyeball
    x, y = E[0][k][0] - CX, E[0][k][1]
    ox, oy = mix(E[0][k], E[3][k], .25)
    put(("Ei", k), ox - CX, oy, ball(ox - CX, oy, -7))
strip([("Ei", k) for k in range(NK)], [("E", 0, k) for k in range(NK)], True)
for r in range(5):
    strip([("E", r, k) for k in range(NK)], [("E", r + 1, k) for k in range(NK)], True)
O = lambda k: ("E", 5, k)

# ---------------------------------------------------------------- nose bridge and nose
# profile: shallow curved bridge, short upturned tip, underside tucked straight back
A = [(450, 265), (484, 261), (513, 258), (541, 256.5), (568, 257), (597, 262), (621, 273.5), (641, 289), (657, 307), (672, 276)]
B = [(26, 452, 263.5), (20, 485, 259.5), (15, 513, 256), (12, 541, 254), (11, 568, 254), (11.5, 597, 257.5),
     (12, 621, 265.5), (11.5, 641, 276), (9.5, 658, 289), (7.5, 673, 273)]
CC = [(24, 598, 252), (23, 622, 256), (22, 643, 260.5), (20, 661, 266), (16, 675, 265)]
B, CC = ([(x + CX, y, d) for x, y, d in q] for q in (B, CC))
for i, (y, d) in enumerate(A):
    put(("A", i), 0, y, d)
for i, (x, y, d) in enumerate(B):
    put(("B", i), x - CX, y, d)
for i, (x, y, d) in enumerate(CC):
    put(("C", i), x - CX, y, d)
col_c = [O(4), O(3), O(2), O(1), O(0)] + [("C", i) for i in range(5)]
for i in range(9):
    quad(("A", i), ("B", i), ("B", i + 1), ("A", i + 1))
    if i < 6:
        quad(("B", i), col_c[i], col_c[i + 1], ("B", i + 1))
# nose wing: an inset loop over two cells gives the wing its own volume
wing = [("B", 6), ("C", 1), ("C", 2), ("C", 3), ("B", 8), ("B", 7)]
for i, v in enumerate([(445.5, 629, 266), (451, 630, 260), (451.5, 643, 264), (449.5, 656, 268.5), (443.5, 655, 282), (444.5, 642, 274)]):
    put(("w", i), v[0] - CX, v[1], v[2])
strip(wing, [("w", i) for i in range(6)], True)
quad(("w", 0), ("w", 1), ("w", 2), ("w", 5))
quad(("w", 5), ("w", 2), ("w", 3), ("w", 4))
# nostril: inset the open quad, then push it up into the nose
rim = [("B", 8), ("C", 3), ("C", 4), ("B", 9)]
cen = sum(P[k] for k in rim) / 4
for name, t, off in (("n1", .50, (0, 0, 0)), ("n2", .40, (0, 0, 0)), ("n3", .2, (0, 0, 0))):
    for i, k in enumerate(rim):
        P[(name, i)] = cen + (P[k] - cen) * t + np.array(off, float)
strip(rim, [("n1", i) for i in range(4)], True)
strip([("n1", i) for i in range(4)], [("n2", i) for i in range(4)], True)
strip([("n2", i) for i in range(4)], [("n3", i) for i in range(4)], True)
quad(*[("n3", i) for i in range(4)])

# ---------------------------------------------------------------- mouth fan (t = 0 top centre .. 15 bottom centre)
R1 = ab([(56, 651), (84, 671), (115, 682), (148, 688), (157, 706), (156, 728), (148, 752), (130, 776), (98, 802),
         (68, 818.5), (44, 829), (21, 837), (0, 841)])
XS = [0, 8, 16, 24, 31, 37, 42, 45.5, 48, 45.5, 41, 34.5, 26.5, 17.5, 8.5, 0]


def lip_ring(xc, up, down):                      # flattened ellipse around a gently smiling line
    out = []
    for t, x in enumerate(XS):
        u = x / 48
        out.append((CX + u * xc, 746 - 4 * u * u + (-up if t < 8 else down if t > 8 else 0) * math.sqrt(1 - u * u)))
    return out


M3, M2, M1, M0 = lip_ring(59, 21, 21), lip_ring(53, 11, 12), lip_ring(50, 5.5, 6.5), lip_ring(48, .7, .9)
blend = lambda f: [mix(a, b, f) for a, b in zip(R1, M3[3:])]
R2, R3, M5 = blend(.24), blend(.45), blend(.64)
M4 = ab([(0, 692), (8, 692), (22, 692)]) + blend(.82)
for i, (x, y, d) in enumerate([(465, 622, 250), (462, 643, 253), (460.5, 662, 256.5), (457, 678, 259)]):
    put(("e", i + 1), x - CX, y, d)
for name, ring in (("R1", R1), ("R2", R2), ("R3", R3), ("M5", M5)):
    for i, (x, y) in enumerate(ring):
        put((name, i + 3), x - CX, y, face_depth(x - CX, y))
lip_top = {"M4": 0, "M3": 1.5, "M2": 4, "M1": 5.5, "M0": 4}
lip_bot = {"M4": 0, "M3": 0, "M2": 3, "M1": 5, "M0": 3.5}
for name, ring in (("M4", M4), ("M3", M3), ("M2", M2), ("M1", M1), ("M0", M0)):
    for t, (x, y) in enumerate(ring):
        amp = (lip_top if t <= 8 else lip_bot)[name]
        fall = max(1 - ((x - CX) / 52.0) ** 2, 0)
        corner = -3 * gauss(x, y, CX + 49, 742, 11, 9)
        put((name, t), x - CX, y, depth(x - CX, y) + amp * fall + corner)
P[("M4", 2)][2] = 259
for t in range(16):                              # simple mouth pocket behind the lips
    s = -1 if t < 8 else (1 if t > 8 else 0)
    m = P[("M0", t)]
    put(("m1", t), m[0] * .97, m[1] + 1.5 * s, m[2] - 9)
    put(("m2", t), m[0] * .85, 745 + s * 10 * max(1 - (m[0] / 48) ** 2, .15), m[2] - 34)
for i in range(7):
    quad(("m2", i), ("m2", i + 1), ("m2", 14 - i), ("m2", 15 - i))
q2 = ("M4", 2)
R = lambda n, t: (n, t)
for up, lo in ((("A", 9), ("M4", 0)),):
    quad(("A", 9), ("B", 9), ("M4", 1), ("M4", 0))
    quad(("B", 9), ("C", 4), q2, ("M4", 1))
quad(O(0), O(19), ("e", 1), ("C", 0))
for i in range(3):
    quad(("C", i), ("e", i + 1), ("e", i + 2), ("C", i + 1))
quad(("C", 3), ("e", 4), q2, ("C", 4))
strip([O(19), O(18), O(17), O(16), O(15)], [("e", 1)] + [("R1", t) for t in range(3, 7)])
rings = [[("e", i + 1)] + [(n, t) for t in range(3, 16)] for i, n in enumerate(("R1", "R2", "R3", "M5"))]
rings.append([("M4", t) for t in range(2, 16)])
for a, b in zip(rings, rings[1:]):
    strip(a, b)
seq = ["M4", "M3", "M2", "M1", "M0", "m1", "m2"]
for a, b in zip(seq, seq[1:]):
    strip([(a, t) for t in range(16)], [(b, t) for t in range(16)])

# ---------------------------------------------------------------- forehead
FH = [[(432, 414), (461, 413), (493, 411), (530, 406), (567, 404), (600, 410), (628, 426)],
      [(432, 368), (464, 368), (499, 368), (536, 369), (573, 373), (606, 383), (635, 398)],
      [(432, 320), (468, 321), (505, 324), (542, 331), (578, 341), (610, 357), (636, 373)],
      [(432, 268), (471, 270), (510, 277), (549, 287), (583, 302), (614, 323), (632, 340)]]
rows = [[("A", 0), ("B", 0)] + [O(k) for k in range(4, 9)]]
for r, row in enumerate(FH):
    rows.append([put(("f", r + 1, i), x - CX, y, face_depth(x - CX, y)) for i, (x, y) in enumerate(row)])
for a, b in zip(rows, rows[1:]):
    strip(a, b)

# ---------------------------------------------------------------- skull: side, back and crown patches
front = [("f", 4, 6), ("f", 3, 6), ("f", 2, 6), ("f", 1, 6)] + [O(k) for k in range(8, 14)] + \
        [("R1", 6), ("R1", 7), ("R1", 8), ("R1", 9)]
YS = [280, 335, 388, 436, 482, 528, 560, 590, 620, 648, 672, 682, 692, 702]
YB = [290, 335, 380, 420, 455, 490, 522, 553, 582, 610, 636, 664, 696, 730]
YC = [285, 332, 378, 420, 456, 490, 522, 553, 583, 612, 640, 670, 704, 740]
BACK_ANG = math.radians(128)


def on_slice(y, th):
    dc = DC(y)
    c, s = math.cos(th), math.sin(th)
    if c >= 0:
        v = np.array([W(y) * s, y, dc + (FRONT(y) - dc) * c])
    else:
        v = np.array([W(y) * s, y, dc + (dc - BACK(y)) * c])
    lo, hi = 0., 2.
    o = np.array([0, y, dc])
    for _ in range(30):
        m = (lo + hi) / 2
        if implicit(*(o + (v - o) * m)) > 0:
            hi = m
        else:
            lo = m
    return o + (v - o) * lo


def sk(r, s):
    return front[r] if s == 0 else ("s", r, s)


def bk(r, j):
    return ("s", r, 8) if j == 0 else ("b", r, j)


for r in range(14):
    p = P[front[r]]
    dc = DC(p[1])
    th0 = math.atan2(p[0] / W(p[1]), max((p[2] - dc) / (FRONT(p[1]) - dc), 0.02))
    for s in range(1, 9):
        u = s / 8
        y = p[1] * (1 - u) * (1 - 2 * u) + YS[r] * 4 * u * (1 - u) + YB[r] * u * (2 * u - 1)
        P[("s", r, s)] = on_slice(y, th0 + (BACK_ANG - th0) * u)
    for j in range(1, 7):
        u = j / 6
        P[("b", r, j)] = on_slice(YB[r] + (YC[r] - YB[r]) * u, BACK_ANG + (math.pi - BACK_ANG) * u)
        if j == 6:
            P[("b", r, j)][0] = 0
# jaw corner / hairline row, given directly because the neck starts here
R13 = [(172, 748, 130), (188, 735, 78), (198, 715, 32), (190, 704, -15), (170, 702, -62), (138, 708, -100),
       (103, 722, -136), (70, 730, -160)]
for s, v in enumerate(R13, 1):
    P[("s", 13, s)] = np.array(v, float)
for j in range(1, 7):
    u = j / 6
    P[("b", 13, j)] = np.array([70 * math.cos(u * math.pi / 2) if j < 6 else 0, 730 + 10 * u,
                                -160 - 18 * math.sin(u * math.pi / 2)])
# ear opening: columns 3..5, rows 5..10
for r in range(5, 11):
    u = (r - 5) / 5
    y = 538 + (669 - 538) * u
    for s, d in ((3, -3 + 12 * u), (4, -57 + 20 * u), (5, -89 + 32 * u)):
        P[("s", r, s)] = np.array([side_x(y, d), y, d])
for r in range(13):
    for s in range(8):
        if s in (3, 4) and 5 <= r < 10:
            continue
        if r == 9 and s == 0:
            quad(O(13), O(14), sk(10, 1), sk(9, 1))
            quad(O(14), O(15), ("R1", 6), sk(10, 1))
        else:
            quad(sk(r, s), sk(r + 1, s), sk(r + 1, s + 1), sk(r, s + 1))
    for j in range(6):
        quad(bk(r, j), bk(r + 1, j), bk(r + 1, j + 1), bk(r, j + 1))


def tp(i, s):                                    # i 0 centre..6 side, s 0 front..8 back
    if s == 0:
        return ("f", 4, i)
    if i == 6:
        return sk(0, s)
    if s == 8:
        return bk(0, 6 - i)
    return ("t", i, s)


for i in range(6):
    for s in range(1, 8):
        a = math.pi * s / 8
        f0, b0, e0 = P[tp(i, 0)], P[tp(i, 8)], P[tp(6, s)]
        v = f0 + (b0 - f0) * s / 8
        h = 151 + (e0[1] - 151) * (i / 6) ** 2
        P[("t", i, s)] = project([v[0] + (e0[0] - v[0]) * (i / 6) ** 3, min(v[1], v[1] + (h - v[1]) * math.sin(a)), v[2]])
        if i == 0:
            P[("t", i, s)][0] = 0
for i in range(6):
    for s in range(8):
        quad(tp(i, s), tp(i + 1, s), tp(i + 1, s + 1), tp(i, s + 1))

# ---------------------------------------------------------------- neck down to the collar
top = [("R1", t) for t in range(15, 8, -1)] + [("s", 13, s) for s in range(1, 9)] + [("b", 13, j) for j in range(1, 7)]
N1 = [(0, 845, 176), (20, 843, 175), (43, 836, 171), (68, 825, 162), (98, 810, 150), (131, 789, 132), (153, 774, 106),
      (166, 759, 74), (172, 745, 40), (166, 735, 2), (154, 731, -38), (137, 733, -78), (113, 737, -112), (84, 741, -140),
      (62, 745, -156)]
for i in range(1, 7):
    u = i / 6
    N1.append((62 * math.cos(u * math.pi / 2) if i < 6 else 0, 745 + 10 * u, -156 - 12 * math.sin(u * math.pi / 2)))
for i, v in enumerate(N1):
    put(("N", 1, i), *v)
NR = [(836, 104, 98, 800, -14, 784, -153), (862, 80, 93, 842, -28, 812, -146), (906, 70, 94, 876, -36, 844, -150),
      (950, 68, 106, 908, -43, 876, -160), (991, 80, 138, 925, -51, 898, -176), (1021, 98, 174, 938, -58, 914, -192),
      (1049, 115, 206, 950, -63, 930, -206)]
for r, (yf, df, w, ys, ds, yb, db) in enumerate(NR, 2):
    for i in range(21):
        a = math.pi * i / 20
        c, s = math.cos(a), math.sin(a)
        if c >= 0:
            put(("N", r, i), w * s, ys + (yf - ys) * c ** 1.3, ds + (df - ds) * c)
        else:
            put(("N", r, i), w * s, ys + (yb - ys) * (-c) ** 1.3, ds + (ds - db) * c)
        if i in (0, 20):
            P[("N", r, i)][0] = 0
strip(top, [("N", 1, i) for i in range(21)])
for r in range(1, 8):
    strip([("N", r, i) for i in range(21)], [("N", r + 1, i) for i in range(21)])

# ---------------------------------------------------------------- ear, grown out of the opening
hole = [("s", 5, 3), ("s", 5, 4), ("s", 5, 5)] + [("s", r, 5) for r in range(6, 11)] + [("s", 10, 4), ("s", 10, 3)] + \
       [("s", r, 3) for r in range(9, 5, -1)]
RIM = [(247, 519, 6), (264, 510, -24), (283, 521, -56), (288, 545, -75), (286, 573, -82), (279, 600, -78),
       (266, 625, -66), (251, 648, -50), (237, 666, -34), (219, 675, -13), (217, 652, 4), (227, 624, 11),
       (236, 588, 12), (244, 550, 10)]
RIM = [(x - .35 * max(0, x - 240), y + 15, d - 28 - .14 * (603 - y - 15)) for x, y, d in RIM]
n_ear = np.array([.84, 0, .54])
c_ear = np.array([246., 603., -60.])
for i, (h, v) in enumerate(zip(hole, RIM)):
    v = np.array(v, float)
    back = 1.0 if 1 <= i <= 8 else 0.25
    P[("ear", 0, i)] = P[h] + (v - P[h]) * (.55 if back == 1 else .5) + np.array([0, 0, -7 * back])
    P[("ear", 1, i)] = v - n_ear * 4 * back
    rel = v - c_ear
    P[("ear", 2, i)] = c_ear + rel * .95 + n_ear * (5 if back == 1 else -1)
    P[("ear", 3, i)] = c_ear + rel * .82 + n_ear * (3 if back == 1 else -7)
    P[("ear", 4, i)] = c_ear + rel * .72 - n_ear * 9
    P[("ear", 5, i)] = c_ear + rel * np.array([.52, .55, .52]) + np.array([-3, 8, 4]) - n_ear * 5
    P[("ear", 6, i)] = c_ear + rel * np.array([.34, .36, .34]) + np.array([-5, 14, 7]) - n_ear * 20
strip(hole, [("ear", 0, i) for i in range(14)], True)
for r in range(6):
    strip([("ear", r, i) for i in range(14)], [("ear", r + 1, i) for i in range(14)], True)
e6 = [("ear", 6, i) for i in range(14)]
# grid cap: 2 columns x 5 rows needs one middle line
for i in range(1, 5):
    P[("earc", i)] = (P[e6[2 + i]] + P[e6[(14 - i) % 14]]) / 2 - n_ear * 3
mid = [e6[1]] + [("earc", i) for i in range(1, 5)] + [e6[8]]
strip(mid, [e6[2 + i] for i in range(6)])
strip(mid, [e6[(14 - i) % 14] for i in range(6)])

# ---------------------------------------------------------------- relax
on_mesh = {k for f in F for k in f}
P = {k: v for k, v in P.items() if k in on_mesh}  # drops the points inside the ear opening
nb = {k: set() for k in P}
for f in F:
    for a, b in zip(f, f[1:] + f[:1]):
        nb[a].add(b)
        nb[b].add(a)
hs = set(hole)
skull = [k for k in P if k[0] in "stb" and len(k) == 3 and k not in hs and not (k[0] in "sb" and k[1] == 13)]
free = {k for k in skull if k[0] in "sb" and k[1] >= 11 and (k[0] == "b" or k[2] >= 5)}
for _ in range(60):
    new = {}
    for k in skull:
        m = sum(P[n] for n in nb[k]) / len(nb[k])
        if k[0] == "t" and k[1] == 0 or k[0] == "b" and k[2] == 6:
            m[0] = 0
        q = P[k] * .5 + m * .5
        new[k] = q if k in free else project(q)
        if k[0] == "t" and k[1] == 0 or k[0] == "b" and k[2] == 6:
            new[k][0] = 0
    P.update(new)
# depth-only smoothing of the open cheek/jaw/brow area keeps the traced front view intact
soft = [k for k in P if k[0] in ("R1", "R2", "R3", "M5") and k[1] < 15 or k[0] == "E" and k[1] in (3, 4)
        or k[0] == "E" and k[1] == 5 and 5 <= k[2] <= 18]
for _ in range(3):
    new = {k: P[k][2] * .5 + .5 * sum(P[n][2] for n in nb[k]) / len(nb[k]) for k in soft}
    for k, d in new.items():
        P[k][2] = d
under = [("N", r, i) for r in (1, 2, 3) for i in range(21)]
for _ in range(2):
    new = {}
    for k in under:
        m = sum(P[n] for n in nb[k]) / len(nb[k])
        if k[2] in (0, 20):
            m[0] = 0
        new[k] = P[k] * .6 + m * .4
    P.update(new)


# ---------------------------------------------------------------- Blender objects
# (materials come from anime_filter.py)
exec(compile(open(TOOLS + "anime_filter.py").read(), "anime_filter.py", "exec"))


def make(name, verts, faces, mats, mat_idx=None, subsurf=False, merge=True):
    old = bpy.data.objects.get(name)
    if old:
        me = old.data
        bpy.data.objects.remove(old, do_unlink=True)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    for m in mats:
        me.materials.append(m)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.faces.ensure_lookup_table()
    ff = min(bm.faces, key=lambda f: f.calc_center_median().y)
    if ff.normal.y > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat_idx:
        me.polygons.foreach_set("material_index", mat_idx)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    mm = ob.modifiers.new("Mirror", "MIRROR")
    mm.use_mirror_merge = merge
    mm.use_clip = merge
    mm.merge_threshold = 0.0001
    if subsurf:
        sm = ob.modifiers.new("Subdivision", "SUBSURF")
        sm.levels = 0                            # level 0 shows the sheet's density; raise to 1 to smooth
        sm.render_levels = 1
    return ob


coll = bpy.data.collections.get("FemaleMage_Head") or bpy.data.collections.new("FemaleMage_Head")
if coll.name not in bpy.context.scene.collection.children:
    bpy.context.scene.collection.children.link(coll)
used = {k for f in F for k in f}
keys = [k for k in P if k in used]
head_mi = [1 if any(k[0] == "m2" for k in f) or sum(k[0] == "m1" for k in f) >= 2 else 0 for f in F]
idx = {k: i for i, k in enumerate(keys)}
head = make("Head", [world(P[k]) for k in keys], [[idx[k] for k in f] for f in F], [M_SKIN, M_MOUTH], head_mi, subsurf=True)

# eye shell: elliptical pupil and iris rings, then white out to just behind the lids
icx, icy = IRIS_C
ia, ib = IRIS_AB
SEG = NK
E0 = [np.array([x - CX, y]) for x, y in E[0]]
ang = [math.atan2((q[1] - icy) / ib, (q[0] - icx) / ia) for q in E0]
rho = [.14, .27, .40, .58, .76, .90, 1.0]
ring2d = [[np.array([icx + ia * k * math.cos(t), icy + ib * k * math.sin(t)]) for t in ang] for k in rho]
mid_e = np.array([icx + 8, icy])
rim_e = [mid_e + (q - mid_e) * 1.07 for q in E0]
for f in (.5, 1.0):
    ring2d.append([a + (b - a) * f for a, b in zip(ring2d[6], rim_e)])
ev = [(icx, icy)] + [tuple(q) for ring in ring2d for q in ring]
ev = [np.array([x, y, ball(x, y)]) for x, y in ev]
ef, em = [], []
for s in range(SEG):
    ef.append((0, 1 + s, 1 + (s + 1) % SEG))
    em.append(3)
for r in range(len(ring2d) - 1):
    for s in range(SEG):
        n = (s + 1) % SEG
        ef.append((1 + r * SEG + s, 1 + (r + 1) * SEG + s, 1 + (r + 1) * SEG + n, 1 + r * SEG + n))
        low = math.sin(ang[s]) + math.sin(ang[n]) > .55
        em.append(3 if r < 2 else (2 if low else 1) if r < 5 else 3 if r == 5 else 0)
eye = make("Eyes", [world(p) for p in ev], ef, [M_WHITE, M_IRIS, M_IRIS_LOW, M_PUPIL], em, merge=False)

# catch-light: same screen side on both eyes, so it is not mirrored
hv, hf = [], []
for side in (1, -1):
    base = len(hv)
    hx, hy = side * icx - 19, icy - 23
    for kx in [(0, 0)] + [(9.5 * math.cos(t * math.pi / 6), 11 * math.sin(t * math.pi / 6)) for t in range(12)]:
        x, y = hx + kx[0], hy + kx[1]
        hv.append(np.array([x, y, ball(abs(x), y, 1.6)]))
    hf += [(base, base + 1 + t, base + 1 + (t + 1) % 12) for t in range(12)]
shine = make("EyeShine", [world(p) for p in hv], hf, [M_SHINE], merge=False)
shine.modifiers.clear()


def smooth_line(pts, m):                         # Catmull-Rom through the traced points
    q = [np.array(a, float) for a in pts]
    q = [2 * q[0] - q[1]] + q + [2 * q[-1] - q[-2]]
    out = []
    for i in range(1, len(q) - 2):
        for j in range(m):
            t = j / m
            a, b, c, d = q[i - 1:i + 3]
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [q[-2]]


def band(lines):                                 # closed tube from four matching 3D lines
    n, v, f = len(lines[0]), [p for l in lines for p in l], []
    for i in range(n - 1):
        for r in range(4):
            q = (r + 1) % 4
            f.append((r * n + i, r * n + i + 1, q * n + i + 1, q * n + i))
    return v, f + [(0, n, 2 * n, 3 * n), (n - 1, 4 * n - 1, 3 * n - 1, 2 * n - 1)]


def join(*parts):
    v, f = [], []
    for a, b in parts:
        f += [tuple(i + len(v) for i in q) for q in b]
        v += a
    return v, f


on_face = lambda pts, lift: [np.array([x, y, face_depth(x, y) + lift]) for x, y in pts]
bt = smooth_line([(80, 449), (95, 441), (118, 436.5), (142, 436.5), (165, 440.5), (186, 448), (204, 460)], 2)
bb = smooth_line([(81, 453), (96, 448.5), (118, 445), (142, 445), (164, 448), (185, 454), (203.5, 462)], 2)
bv, bf = band([on_face(bb, 4), on_face(bt, 4), on_face(bt, -3), on_face(bb, -3)])
brow = make("Eyebrows", [world(p) for p in bv], bf, [M_LASH], merge=False)

# upper lash: thick band on the lid edge, wing at the outer corner, short tail down the side
lo2 = smooth_line([tuple(q) for q in E0[1:13]], 2)
hi2 = smooth_line([(77, 562), (78, 543), (88, 523), (105, 509), (125, 502), (145, 502), (166, 507), (187, 517), (207, 534),
                   (227, 559), (209, 585), (195, 603)], 2)
ld = lambda x, y: ball(min(x, 206), y)
Lf = [np.array([x, y, ld(x, y) + 8.5]) for x, y in lo2]
Lb = [np.array([x, y, ld(x, y) + 1]) for x, y in lo2]
Hf = [np.array([h[0], h[1], ld(*l) + 11 + 6 * min(i / 12, 1) - .55 * max(h[0] - l[0], 0)])
      for i, (h, l) in enumerate(zip(hi2, lo2))]
Hb = [p - np.array([0, 0, 7]) for p in Hf]
# thin fold line above the lid
ft = smooth_line([(86, 506), (100, 496), (122, 489), (146, 488.5), (168, 494)], 2)
fb = [q + np.array([0, 2.6 * math.sin(math.pi * i / (len(ft) - 1)) + .3]) for i, q in enumerate(ft)]


def fold_d(q, lift):                             # follow the actual lid mesh between the ball and the face
    return np.array([q[0], q[1], max(face_depth(*q), ball(q[0], q[1], 7)) + lift])


fold = band([[fold_d(q, 2.5) for q in fb], [fold_d(q, 2.5) for q in ft], [fold_d(q, -3) for q in ft], [fold_d(q, -3) for q in fb]])
lv, lf = join(band([Lf, Hf, Hb, Lb]), fold)
lash = make("Eyelashes", [world(p) for p in lv], lf, [M_LASH], merge=False)

for o in (eye, brow, lash, shine):
    o.parent = head
print("half: verts", len(keys), "faces", len(F), "non-quads", sum(len(f) != 4 for f in F))
sm = eye.modifiers.new("Subdivision", "SUBSURF")
sm.levels, sm.render_levels = 1, 1

# painted shadow for the filter: 1 = always in shade (under the chin, under the nose, inside the ear)
bias = {("A", 9): .85, ("B", 9): .5, ("R1", 9): .08, ("s", 13, 1): .25, ("s", 13, 2): .4, ("s", 13, 3): .5,
        ("s", 12, 1): .06, ("s", 12, 2): .14, ("s", 12, 3): .2}
for i in range(21):
    f = max(0., 1 - max(0, i - 9) / 4)
    for r_, v in ((1, 1), (2, 1), (3, 1), (4, .9), (5, .25)):
        bias[("N", r_, i)] = v * f
for i in range(14):
    bias[("ear", 5, i)] = bias[("ear", 6, i)] = 1.
for i in range(1, 5):
    bias[("earc", i)] = 1.
at = head.data.attributes.new("shade_bias", "FLOAT", "POINT")
at.data.foreach_set("value", [bias.get(k, 0.) for k in keys])
# outline thickness mask: none on lids, lips and nose, where the shell would fold into dots
vg = head.vertex_groups.new(name="Outline")
for i, k in enumerate(keys):
    n0 = k[0]
    off = n0 in ("Ei", "M0", "m1", "m2", "n1", "n2", "n3")
    off = off or n0 == "M1" and 3 < k[1] < 13 or n0 == "C" and k[1] >= 3
    off = off or n0 == "E" and k[1] <= 2 or n0 in "AB" and k[1] == 9
    if n0 == "M0" and k[1] in (0, 1, 14, 15):       # keep the profile line closed at the lips
        off = False
    vg.add([i], 0.0 if off else 1.0, "REPLACE")
# smooth guide normals for the filter (x stored unsigned: the Mirror modifier does not flip attributes)
guide = []
for k in keys:
    if k[0] in ("N", "ear", "earc", "Ei", "m1", "m2"):
        guide += [0., 0., 0.]
        continue
    x, y, d = P[k]
    v = np.array([abs(x) / 250 ** 2, -(d + 10) / 285 ** 2, (470 - y) / 330 ** 2])
    guide += list(v / np.linalg.norm(v))
gn = head.data.attributes.new("toon_normal", "FLOAT_VECTOR", "POINT")
gn.data.foreach_set("vector", guide)
setup_filter(head, [head, eye, brow, lash, shine])
