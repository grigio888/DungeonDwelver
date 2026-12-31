"""Female mage head: quad mesh traced from references/female_mage/topology_head.webp.

Authoring space is reference pixels: x = px-432 (character's left), y = py (down),
d = depth towards the viewer. The right half is mirrored by a modifier.
Run inside Blender: exec(compile(open(p).read(), p, "exec"), {"__name__": "__main__"})
"""
import math
import bpy
import bmesh
import numpy as np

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
           (400, 253.5), (430, 254), (460, 252), (500, 248), (530, 243), (560, 237), (600, 228), (640, 218),
           (677, 205), (700, 194), (740, 172), (760, 157), (780, 134), (793, 117), (803, 101), (820, 71),
           (830, 49), (840, 23), (844, 6)], True)
DC = table([(151, -20), (400, -20), (560, -12), (640, 5), (680, 25), (700, 45), (740, 80), (768, 125),
            (803, 185), (820, 207), (830, 224), (841, 243), (844, 246)])
FRONT = table([(151, -20), (155, 50), (165, 95), (189, 150), (224, 198), (268, 234), (320, 258), (373, 270),
               (421, 273), (457, 271), (485, 265), (509, 260), (560, 256), (600, 257), (650, 264), (690, 274),
               (730, 275), (770, 273), (793, 276), (810, 276), (828, 266), (841, 248), (844, 246)], True)
BACK = table([(151, -20), (155, -78), (165, -118), (190, -170), (224, -212), (268, -250), (320, -280), (373, -297),
              (421, -303), (470, -300), (520, -288), (570, -268), (620, -238), (660, -210), (690, -188),
              (720, -172), (760, -160)], True)
PX, QF, QB = 2.6, 2.0, 2.1


def depth(x, y):
    r = min(abs(x) / max(W(y), 1e-3), 0.995)
    return DC(y) + (FRONT(y) - DC(y)) * (1 - r ** PX) ** (1 / QF)


def implicit(x, y, d):
    if y <= 151.01:
        return 9.0
    dc = DC(y)
    f = d >= dc
    D = (FRONT(y) - dc) if f else (dc - BACK(y))
    return (abs(x) / W(y)) ** (PX if f else 2.2) + (abs(d - dc) / D) ** (QF if f else QB) - 1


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
    return W(y) * (1 - min(abs(d - dc) / D, 1) ** (QF if d >= dc else QB)) ** (1 / (PX if d >= dc else 2.2))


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
    d += 5 * gauss(x, y, 105, 655, 55, 45)      # cheek apple
    d += 3 * gauss(x, y, 95, 458, 60, 14)       # brow ridge
    d -= 9 * gauss(x, y, 58, 497, 30, 22)       # inner socket under the brow
    d -= 5 * gauss(x, y, 0, 772, 60, 9)         # hollow under the lower lip
    return d


# ---------------------------------------------------------------- eye
EYE_C, EYE_R = np.array([95.5, 545.0, 146.0]), 95.0
IRIS_XY = (550 - CX, 545.0)


def ball(x, y, off=0.0):
    r = EYE_R + off
    return EYE_C[2] + math.sqrt(max(r * r - (x - EYE_C[0]) ** 2 - (y - EYE_C[1]) ** 2, 100))


E = [None] * 6
E[0] = [(495, 560), (499, 548), (505, 538), (513, 529), (523, 522), (537, 517.5), (554, 516), (572, 518), (588, 524),
        (601, 533), (611, 543), (609, 553), (604, 562), (596, 570), (585, 577), (571, 581), (555, 583), (538, 582),
        (521, 579), (505, 572)]
E[3] = [(478, 565), (479, 541), (484, 521), (493, 505), (509, 493), (533, 487), (558, 485), (585, 488), (608, 498),
        (628, 517), (638, 543), (635, 560), (627, 575), (614, 587), (596, 595), (573, 600), (549, 600.5), (526, 598),
        (505, 592.5), (488, 582)]
E[4] = [(467, 563), (467, 537), (474, 512), (485, 494), (504, 478), (531, 473), (561, 470), (591, 472), (617, 484),
        (637, 506), (646, 542), (643, 567), (634, 587), (618, 602), (597, 611), (571, 613), (545, 611), (520, 606),
        (497, 598), (478, 585)]
E[5] = [(456, 562), (456, 538), (461, 513), (473, 489), (491, 464), (529, 458), (563, 453), (596, 455), (623, 466),
        (643, 490), (653, 541), (650, 572), (640, 598), (622, 616), (597, 627), (570, 630), (542, 625), (517, 616),
        (492, 603), (468, 590)]
NK = 20
mix = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
E[1] = [mix(a, b, .2) for a, b in zip(E[0], E[3])]
E[2] = [mix(a, b, .62 if 2 <= k <= 9 else .52) for k, (a, b) in enumerate(zip(E[0], E[3]))]
inner_d = {0: 251, 1: 250, 2: 252, 3: 259, 19: 250}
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
A = [(457, 272), (485, 266), (509, 262), (533, 262), (554, 265), (580, 272), (607, 283), (633, 297), (656, 299), (677, 284)]
B = [(458, 459, 270), (453, 486, 263), (447, 510, 258), (444, 534, 258), (444, 556, 261), (445, 583, 267),
     (447, 608, 276), (450, 634, 289), (448, 658, 291), (440, 677, 282)]
CC = [(456, 586, 257), (459, 612, 264), (471, 642, 269), (473, 662, 268), (463, 678, 270)]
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
for i, v in enumerate([(449, 621, 279), (458, 623, 270), (469, 645, 274), (469, 659, 275), (453, 656, 287), (454, 639, 284)]):
    put(("w", i), v[0] - CX, v[1], v[2])
strip(wing, [("w", i) for i in range(6)], True)
quad(("w", 0), ("w", 1), ("w", 2), ("w", 5))
quad(("w", 5), ("w", 2), ("w", 3), ("w", 4))
# nostril: inset the open quad, then push it up into the nose
rim = [("B", 8), ("C", 3), ("C", 4), ("B", 9)]
cen = sum(P[k] for k in rim) / 4
for name, t, off in (("n1", .60, (0, -1, 0)), ("n2", .50, (1, -10, -8)), ("n3", .25, (2, -16, -16))):
    for i, k in enumerate(rim):
        P[(name, i)] = cen + (P[k] - cen) * t + np.array(off, float)
strip(rim, [("n1", i) for i in range(4)], True)
strip([("n1", i) for i in range(4)], [("n2", i) for i in range(4)], True)
strip([("n2", i) for i in range(4)], [("n3", i) for i in range(4)], True)
quad(*[("n3", i) for i in range(4)])

# ---------------------------------------------------------------- mouth fan (t = 0 top centre .. 15 bottom centre)
R1 = [(492, 617), (516, 630), (541, 643), (569, 658), (581, 686), (583, 714), (577, 740), (561, 768), (530, 802),
      (501, 818), (476, 829), (454, 837), (432, 840)]
R2 = [(490, 636), (509, 646), (526, 660), (546, 676), (558, 697), (562, 720), (556, 746), (540, 771), (519, 790),
      (494, 805), (473, 817), (453, 825), (432, 828)]
R3 = [(489, 654), (500, 661), (512, 674), (527, 688), (539, 705), (544, 726), (539, 748), (526, 766), (508, 779),
      (487, 792), (469, 801), (451, 808), (432, 810)]
M5 = [(485, 679), (493, 683), (502, 691), (514, 701), (525, 714), (530, 728), (526, 745), (515, 758), (499, 769),
      (481, 780), (466, 787), (449, 792), (432, 793)]
M4 = [(432, 691), (444, 690), (466, 690), (477, 693), (487, 698), (496, 704), (506, 711), (515, 720), (519, 729),
      (516, 741), (507, 751), (493, 761), (477, 770), (463, 776), (448, 780), (432, 780)]
M3 = [(432, 707), (444, 706), (461, 706), (473, 709), (483, 713), (491, 717), (499, 721), (507, 725), (512, 730),
      (509, 738), (501, 745), (488, 753.5), (474, 761), (461, 766), (447, 769), (432, 770)]
M2 = [(432, 716), (444, 714), (458, 715), (470, 718), (480, 721.5), (488, 724), (495, 726.5), (501, 728.5), (506, 730.5),
      (502, 735), (495, 740), (484, 747), (472, 753), (459, 757.5), (446, 760), (432, 760.5)]
M1 = [(432, 724.5), (444, 723), (458, 723), (469, 724.5), (479, 726), (486, 727.5), (493, 729), (498.5, 730), (503, 731),
      (499, 733.5), (492, 737), (482, 741), (471, 745), (458.5, 748.5), (445.5, 750), (432, 750.5)]
M0 = [(432, 734), (444, 732.8), (457, 732), (468, 732), (478, 732), (485, 731.8), (491, 731.6), (496, 731.4), (500, 731.3),
      (496, 731.9), (490, 732.5), (481, 733), (470, 733.4), (457.5, 733.8), (444, 734.8), (432, 735.6)]
for i, (x, y, d) in enumerate([(468, 607, 252), (473, 627, 254), (481, 650, 256), (477, 676, 262)]):
    put(("e", i + 1), x - CX, y, d)
for name, ring in (("R1", R1), ("R2", R2), ("R3", R3), ("M5", M5)):
    for i, (x, y) in enumerate(ring):
        put((name, i + 3), x - CX, y, face_depth(x - CX, y))
lip_top = {"M4": 0, "M3": 3, "M2": 9, "M1": 15, "M0": 5}
lip_bot = {"M4": 0, "M3": -1, "M2": 5, "M1": 13, "M0": 4}
for name, ring in (("M4", M4), ("M3", M3), ("M2", M2), ("M1", M1), ("M0", M0)):
    for t, (x, y) in enumerate(ring):
        amp = (lip_top if t <= 8 else lip_bot)[name]
        fall = max(1 - ((x - CX) / 76.0) ** 2, 0)
        corner = -5 * gauss(x, y, 506, 731, 16, 12)
        put((name, t), x - CX, y, depth(x - CX, y) + amp * fall + corner)
P[("M4", 2)][2] = 270
for t in range(16):                              # simple mouth pocket behind the lips
    s = -1 if t < 8 else (1 if t > 8 else 0)
    m = P[("M0", t)]
    put(("m1", t), m[0] * .97, m[1] + 2.5 * s, m[2] - 12)
    put(("m2", t), m[0] * .85, 733 + s * 13 * max(1 - (m[0] / 72) ** 2, .15), m[2] - 42)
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
FH = [[(432, 421), (461, 421), (493, 420), (531, 417), (568, 417), (601, 424), (629, 440)],
      [(432, 373), (464, 373), (499, 374), (536, 376), (573, 381), (606, 392), (635, 410)],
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
YS = [280, 335, 390, 440, 484, 522, 550, 577, 604, 631, 657, 669, 681, 692]
YB = [290, 335, 380, 420, 455, 490, 522, 553, 582, 610, 636, 664, 693, 722]
YC = [285, 332, 378, 420, 456, 490, 522, 553, 583, 612, 640, 669, 701, 735]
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
R13 = [(165, 743, 140), (180, 728, 85), (191, 706, 35), (184, 693, -15), (166, 694, -62), (137, 703, -100),
       (103, 714, -130), (70, 722, -148)]
for s, v in enumerate(R13, 1):
    P[("s", 13, s)] = np.array(v, float)
for j in range(1, 7):
    u = j / 6
    P[("b", 13, j)] = np.array([70 * math.cos(u * math.pi / 2) if j < 6 else 0, 722 + 13 * u,
                                -148 - 17 * math.sin(u * math.pi / 2)])
# ear opening: columns 3..5, rows 5..10
for r in range(5, 11):
    u = (r - 5) / 5
    y = 528 + (654 - 528) * u
    for s, d in ((3, 34 - 6 * u), (4, -20 + 2 * u), (5, -52 + 14 * u)):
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
N1 = [(0, 850, 205), (20, 848, 203), (43, 841, 198), (68, 829, 188), (99, 810, 178), (131, 784, 160), (150, 768, 128),
      (161, 755, 88), (166, 740, 45), (158, 727, 2), (151, 723, -38), (135, 723, -76), (113, 726, -106), (82, 728, -131),
      (62, 735, -148)]
for i in range(1, 7):
    u = i / 6
    N1.append((62 * math.cos(u * math.pi / 2) if i < 6 else 0, 735 + 13 * u, -148 - 14 * math.sin(u * math.pi / 2)))
for i, v in enumerate(N1):
    put(("N", 1, i), *v)
NR = [(857, 116, 113, 792, -8, 770, -156), (885, 96, 111, 838, -15, 803, -150), (918, 87, 113, 872, -20, 838, -150),
      (955, 88, 125, 905, -28, 870, -157), (992, 96, 150, 922, -38, 895, -169), (1021, 106, 180, 937, -48, 913, -182),
      (1049, 118, 206, 950, -56, 930, -195)]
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
RIM = [(250, 516, 4), (268, 509, -26), (283, 521, -56), (288, 545, -75), (286, 573, -82), (279, 600, -78),
       (266, 625, -66), (251, 648, -50), (237, 666, -34), (219, 675, -13), (217, 652, 4), (227, 624, 11),
       (236, 588, 12), (244, 550, 10)]
n_ear = np.array([.84, 0, .54])
c_ear = np.array([251., 588., -32.])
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
def material(name, rgb, rough=.6):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    n = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    n.inputs["Base Color"].default_value = (*rgb, 1)
    n.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*rgb, 1)
    return m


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
clay = material("Clay_Skin", (.62, .62, .62))
dark = material("Clay_Dark", (.16, .16, .16))
white = material("Clay_Eye", (.8, .8, .8), .3)
iris = material("Clay_Iris", (.36, .36, .36), .3)
black = material("Clay_Pupil", (.03, .03, .03), .2)

used = {k for f in F for k in f}
keys = [k for k in P if k in used]
idx = {k: i for i, k in enumerate(keys)}
head = make("Head", [world(P[k]) for k in keys], [[idx[k] for k in f] for f in F], [clay], subsurf=True)

# eyeball: polar grid whose pole is the pupil
ax = np.array([IRIS_XY[0], IRIS_XY[1], ball(*IRIS_XY)]) - EYE_C
ax /= np.linalg.norm(ax)
u_ = np.cross([0, 1, 0], ax)
u_ /= np.linalg.norm(u_)
v_ = np.cross(ax, u_)
angs = [math.asin(r / EYE_R) for r in (4, 8, 13, 20, 27, 32, 34)] + [math.radians(a) for a in (30, 40, 52, 66, 82, 100)]
SEG = 20
ev, ef, em = [EYE_C + ax * EYE_R], [], []
for a in angs:
    for s in range(SEG):
        t = 2 * math.pi * s / SEG
        ev.append(EYE_C + EYE_R * (ax * math.cos(a) + math.sin(a) * (u_ * math.cos(t) + v_ * math.sin(t))))
for s in range(SEG):
    ef.append((0, 1 + s, 1 + (s + 1) % SEG))
    em.append(2)
for r in range(len(angs) - 1):
    for s in range(SEG):
        n = (s + 1) % SEG
        ef.append((1 + r * SEG + s, 1 + (r + 1) * SEG + s, 1 + (r + 1) * SEG + n, 1 + r * SEG + n))
        em.append(2 if r < 2 else 1 if r < 5 else 0)
eye = make("Eyes", [world(p) for p in ev], ef, [white, iris, black], em, merge=False)

# eyebrow: thin closed slab following the brow
bt = [(493, 461), (503, 451), (530, 445), (565, 441), (598, 446), (620, 458), (634, 470.5)]
bb = [(495, 465), (504, 465.5), (530, 458.5), (563, 453), (595, 455), (617, 464), (635, 472.5)]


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


bt, bb = smooth_line(bt, 2), smooth_line(bb, 2)
bv, bf = [], []
for lift in (5.5, -3):
    for line in (bt, bb):
        for x, y in line:
            bv.append(np.array([x - CX, y, face_depth(x - CX, y) + lift]))
n = len(bt)
for i in range(n - 1):
    bf += [(i, i + 1, n + i + 1, n + i), (2 * n + i, 3 * n + i, 3 * n + i + 1, 2 * n + i + 1),
           (i, 2 * n + i, 2 * n + i + 1, i + 1), (n + i, n + i + 1, 3 * n + i + 1, 3 * n + i)]
bf += [(0, n, 3 * n, 2 * n), (n - 1, 3 * n - 1, 4 * n - 1, 2 * n - 1)]
brow = make("Eyebrows", [world(p) for p in bv], bf, [dark], merge=False)

# upper lash band: lid edge -> outer edge, ending in the wing at the outer corner
lo = [E[0][k] for k in range(2, 11)]
hi = [(503, 535), (510, 523), (521, 514.5), (536, 508.5), (555, 506.5), (575, 508.5), (595, 515), (613, 526), (632, 538)]
lv, lf = [], []
for line, off in ((lo, 6), (hi, 17), (hi, 11), (lo, 1)):
    for i, (x, y) in enumerate(line):
        extra = 3 * (i / 8) ** 2 if line is hi else 0
        lv.append(np.array([x - CX, y, ball(x - CX, y, off + extra)]))
n = 9
for i in range(n - 1):
    for r in range(4):
        q = (r + 1) % 4
        lf.append((r * n + i, r * n + i + 1, q * n + i + 1, q * n + i))
lf += [(0, n, 2 * n, 3 * n), (n - 1, 4 * n - 1, 3 * n - 1, 2 * n - 1)]
lash = make("Eyelashes", [world(p) for p in lv], lf, [dark], merge=False)

for o in (eye, brow, lash):
    o.parent = head
print("half: verts", len(keys), "faces", len(F), "non-quads", sum(len(f) != 4 for f in F))
