"""Draws the mage's face sprites: mage_eyes.png, mage_eyes_mask.png, mage_iris.png, mage_brows.png, mage_mouth.png.

    python3 draw_face.py

An eye is put together from three layers, so the pupils can move:
  1. eye white   WHITE, darkened towards WHITE_SHADE by 0.62 x mask green (the lid's shadow)
  2. mage_iris   slides around; darkened towards 1E0F0C by 0.45 x mask green
  3. mage_eyes   lashes and lid lines, on top
Layers 1 and 2 only show inside the eye opening (mask red).

Every shape is given in millimetres on the face (u = towards the character's left, z = up).
The character's left eye is drawn; the right eye is its mirror, except for the highlights.
Atlases have 4 columns; one cell per expression, in the order of EYES, BROWS and MOUTHS.
  eyes  : 4 x 4 cells of 512 px, 80 x 80 mm. Rows 0-1 = left/right eye of expressions 0-3, rows 2-3 = 4-7
  brows : 4 x 1 cells of 512 x 256 px, 80 x 40 mm, mirrored by UV for the right side
  mouth : 4 x 2 cells of 512 px, 54 x 54 mm
"""
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).parent
SS = 4

EYES = ["open", "half", "closed", "happy", "angry", "hurt"]
BROWS = ["neutral", "happy", "angry", "hurt"]
MOUTHS = ["neutral", "happy", "angry", "hurt", "talk_a", "talk_o", "talk_e", "smile"]

LASH, LASH_TIP = "35190F", "5E3324"
BROW, BROW_TIP = "5E3D2C", "7A5440"
CREASE, LINE = "B57A66", "6E3328"
WHITE, WHITE_SHADE = "FAF7F5", "B9AAB4"


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def box(x, r):
    for ax in (0, 1):
        s = np.cumsum(np.pad(x, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)]), axis=ax)
        x = (np.take(s, range(2 * r + 1, s.shape[ax]), ax) - np.take(s, range(0, s.shape[ax] - 2 * r - 1), ax)) / (2 * r + 1)
    return x


def smooth(pts, closed=False, n=24):
    """Catmull-Rom curve through the points (any number of columns)."""
    p = np.array(pts, float)
    q = np.vstack([p[-1], p, p[0], p[1]]) if closed else np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    r = np.vstack(out)
    return r if closed else np.vstack([r, p[-1]])


class Cell:
    def __init__(self, w, h, u0, u1, z0, z1, mirror=False):
        self.w, self.h, self.W, self.H = w, h, w * SS, h * SS
        self.k, self.u0, self.z1, self.mirror = self.W / (u1 - u0), u0, z1, mirror
        x, y = np.meshgrid(np.arange(self.W) + .5, np.arange(self.H) + .5)
        self.u, self.z = x / self.k + u0, z1 - y / self.k
        if mirror:
            self.u = -self.u
        self.c = np.zeros((self.H, self.W, 3))
        self.a = np.zeros((self.H, self.W))
        self.hole, self.shade = self.a, self.a  # eye opening and lid shadow, for eyes that are open

    def px(self, p):
        p = np.asarray(p, float)
        u = -p[:, 0] if self.mirror else p[:, 0]
        return [tuple(q) for q in np.stack([(u - self.u0) * self.k, (self.z1 - p[:, 1]) * self.k], 1)]

    def poly(self, pts):
        im = Image.new("L", (self.W, self.H))
        ImageDraw.Draw(im).polygon(self.px(pts), fill=255)
        return np.asarray(im) / 255.

    def stroke(self, pts, n=24):
        """Points are (u, z, width); ends are rounded."""
        s = smooth(pts, n=n)
        im = Image.new("L", (self.W, self.H))
        d = ImageDraw.Draw(im)
        t = np.gradient(s[:, :2], axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        o = np.stack([-t[:, 1], t[:, 0]], 1) * np.maximum(s[:, 2:3], .05) / 2
        for i in range(len(s) - 1):
            d.polygon(self.px([s[i, :2] + o[i], s[i + 1, :2] + o[i + 1], s[i + 1, :2] - o[i + 1], s[i, :2] - o[i]]), fill=255)
        for q, (cx, cy) in zip(s, self.px(s[:, :2])):
            r = max(q[2], .05) / 2 * self.k
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=255)
        return np.asarray(im) / 255.

    def blur(self, m, mm, down=0.):
        im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8))
        r = np.asarray(im.filter(ImageFilter.GaussianBlur(mm * self.k))) / 255.
        s = int(down * self.k)
        return np.vstack([np.zeros((s, self.W)), r[:-s]]) if s else r

    def over(self, col, m):
        col = rgb(col) if isinstance(col, str) else col
        a = m + self.a * (1 - m)
        n = col * m[..., None] + self.c * (self.a * (1 - m))[..., None]
        self.c = n / np.maximum(a, 1e-6)[..., None]
        self.a = a

    def tint(self, col, m):
        """Colours what is already painted, without adding coverage."""
        self.c += (rgb(col) - self.c) * np.clip(m, 0, 1)[..., None]

    def shrink(self, x):
        return np.asarray(Image.fromarray(x.astype(np.float32)).resize((self.w, self.h), Image.BOX))

    def done(self):
        a = self.shrink(self.a)
        c = np.stack([self.shrink(self.c[..., i] * self.a) for i in range(3)], 2)
        # carry the colour outwards so soft edges never pick up a dark fringe
        ca, cc = a.copy(), c.copy()
        for rad in (1, 2, 4, 8, 16):
            f = lambda x: box(x, rad)
            ba, bc = f(a), np.stack([f(c[..., i]) for i in range(3)], 2)
            m = ca < 1e-3
            ca[m], cc[m] = ba[m], bc[m]
        col = np.where(ca[..., None] > 1e-5, cc / np.maximum(ca, 1e-5)[..., None], self.c.max((0, 1)) * 0 + rgb(LASH))
        return np.dstack([np.clip(col, 0, 1), np.clip(a, 0, 1)])


# ------------------------------------------------------------------ eyes
BOTTOM = [(17.5, -8), (12.5, -16.5), (6, -22.6), (-2, -26), (-12, -26.6), (-22.5, -24.2), (-29.8, -18), (-33.8, -9), (-35, 1)]
IRIS_C, IRIS_R = (-10., -.5), (17.6, 23.2)  # resting place in the left eye (mirrored in the right), and size
IRIS_MM = 60  # width and height covered by mage_iris.png


def lash_colour(c, m):
    c.over(LASH, m)
    c.tint(LASH_TIP, .75 * step(17, 28, c.u) * (m > 0))


def spikes(c, tips):
    """Pointed lashes: (base centre, base width, tip, bend)."""
    m = np.zeros_like(c.a)
    for (bu, bz), w, (tu, tz), bend in tips:
        d = np.array((tu - bu, tz - bz), float)
        n = np.array((-d[1], d[0])) / np.hypot(*d)
        mid = np.array((bu, bz)) + d * .5 + n * bend
        s = smooth([(bu, bz, w), (*mid, w * .55), (tu, tz, .1)])
        m = np.maximum(m, c.stroke(s[::3]))
    return m


def iris():
    """Iris, pupil and highlights on their own, centred, so the game can slide them behind the lashes."""
    c = Cell(512, 512, -IRIS_MM / 2, IRIS_MM / 2, -IRIS_MM / 2, IRIS_MM / 2)
    u, g = c.u / IRIS_R[0], c.z / IRIS_R[1]
    r, an = np.hypot(u, g), np.arctan2(g, u)
    edge = 1.2 / c.k / IRIS_R[0]
    im = step(1 + edge, 1 - edge, r)
    base = rgb("452720") + (rgb("7A4C3B") - rgb("452720")) * step(.55, -.1, g)[..., None]
    base = base + (rgb("C48D6B") - base) * step(-.05, -.85, g)[..., None]
    c.over(base, im)
    on = im > .02
    c.tint("E8B98F", on * .6 * np.exp(-((r - .66) / .13) ** 2) * step(-.15, -.7, g))
    c.tint("FFE3C4", on * .12 * (.5 + .5 * np.sin(an * 23 + 3 * np.sin(an * 5))) * step(.4, .7, r) * step(.2, -.4, g))
    c.tint("2F1814", on * .92 * step(.86, .94, r))
    p = np.hypot(u / .44, (g - .03) / .42)
    c.tint("6B4032", on * .5 * np.exp(-((p - 1.22) / .09) ** 2) * (g < .2))
    c.tint("23110E", on * step(1.05, .95, p))
    c.tint("24120F", on * .5 * step(.3, .85, g))
    # highlights sit on the viewer's left of both eyes
    c.over("FFFFFF", step(1.03, .97, np.hypot((c.u + 12.2) / 4.6, (c.z - 10.) / 5.6)))
    x, y = c.u - 10.2, c.z + 12.
    c.over("FFF4E8", .95 * step(1.05, .95, np.hypot((x * .87 - y * .5) / 5., (y * .87 + x * .5) / 3.1)))
    return c.done()


def open_eye(c, lid, thick, tail, tips, crease, bottom=BOTTOM):
    lid_s = smooth(lid)
    hole = c.poly(np.vstack([lid_s, smooth(bottom)]))
    # lashes and the shadow they throw
    s = np.c_[lid_s, np.interp(np.linspace(0, 1, len(lid_s)), np.linspace(0, 1, len(thick)), thick)]
    t = np.gradient(s[:, :2], axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    s[:, :2] += np.stack([-t[:, 1], t[:, 0]], 1) * s[:, 2:3] / 2
    lash = np.maximum.reduce([c.stroke(s[::4], n=6), c.stroke(tail), spikes(c, tips)])
    c.shade = c.blur(lash, 1.1, 3.4)
    c.hole = np.maximum(hole, np.minimum(c.blur(hole, .6) > .05, lash))  # tucked under the lashes, so no skin shows between
    # soft lower lid
    low = smooth(bottom)
    i = np.linspace(int(len(low) * .16), int(len(low) * .80), 9).astype(int)
    w = [.3, .9, 1.2, 1.3, 1.3, 1.2, 1., .7, .3]
    c.over("A56B58", .8 * c.stroke([(*low[j], w[k]) for k, j in enumerate(i)]))
    lash_colour(c, lash)
    if crease:
        c.over(CREASE, .85 * c.stroke(crease))


TAIL = [(20.2, 5, 5.6), (21.4, 0, 5.4), (20, -5.5, 4.4), (16.8, -10.6, 2.6), (12.5, -15.2, .3)]


def eye(name, side):
    c = Cell(512, 512, -40, 40, -38, 42, mirror=side == "R")
    if name == "open":
        open_eye(c, [(-34.6, 9), (-32, 14.5), (-28, 18.4), (-22, 22), (-14.5, 24), (-6, 22.9), (2, 19.8), (9, 15.2), (15, 10), (18.6, 4.4), (19, -1)],
                 [1.2, 3.6, 5, 5.4, 5.4, 6, 6.4, 6.4, 6, 5, 4], TAIL,
                 [((13, 18), 6, (22.5, 18.8), 1.2), ((19, 11.5), 6, (29, 14), 1), ((21, 6), 5.5, (30.5, 6.6), .6)],
                 [(-34, 25.5, .3), (-28, 30.6, 1.2), (-19, 34.2, 1.5), (-8, 34.6, 1.4), (3, 31.8, 1), (11, 27.6, .3)])
    elif name == "half":
        open_eye(c, [(-34.8, 1), (-31, 4.6), (-25, 7.4), (-17, 9), (-8, 8.8), (1, 7), (9, 4.2), (15, 1), (18.6, -3), (18.8, -6)],
                 [1.2, 3.6, 5, 5.6, 5.8, 6, 6.2, 6, 5, 4], [(19.6, -1, 5), (20, -5, 4.6), (17.6, -10, 2.8), (13, -15, .3)],
                 [((15, 8), 5.5, (24.5, 8), 1), ((19.5, 3), 5.5, (29.5, 3.4), .8), ((20.6, -1.5), 5, (29.5, -3.6), .4)],
                 [(-32, 15.5, .3), (-24, 19.2, 1.2), (-13, 21, 1.5), (-2, 20, 1.4), (8, 16.6, .9), (14, 13.6, .3)])
    elif name == "closed":
        lash = np.maximum(c.stroke([(-33, -5, .8), (-26, -10.6, 3.4), (-15, -14.4, 4.8), (-3, -14.8, 5.4), (8, -11.4, 5.4), (17, -5, 4.4), (23.5, 2, .4)]),
                          spikes(c, [((4, -13), 4.5, (9, -21), -.8), ((11, -10), 4.8, (19, -17), -1), ((16, -6), 4.8, (27, -10), -1)]))
        lash_colour(c, lash)
        c.over(CREASE, .7 * c.stroke([(-26, 4, .3), (-15, .2, 1.3), (-3, -.4, 1.5), (8, 3, 1.2), (15, 7.6, .3)]))
    elif name == "happy":
        lash = np.maximum(c.stroke([(-32, -12, .8), (-27, -3, 3.6), (-18, 4.4, 5), (-7, 7.4, 5.6), (4, 5.4, 5.6), (13, -1, 4.8), (20.5, -10, .8)]),
                          spikes(c, [((9, 3), 5, (22, 5), 1.2), ((14, -2), 5, (27, -2.4), 1)]))
        lash_colour(c, lash)
        c.over(CREASE, .7 * c.stroke([(-24, 14, .3), (-14, 18, 1.3), (-3, 18.4, 1.5), (7, 15, .3)]))
    elif name == "angry":
        open_eye(c, [(-34.2, -1), (-31, 4), (-25, 8.6), (-17, 12.8), (-8, 16), (1, 17), (9, 14.8), (15, 10), (18.6, 4.2), (19, -1)],
                 [2, 5, 6.2, 6.6, 6.8, 6.8, 6.6, 6.2, 5, 4], TAIL,
                 [((13, 18), 6, (23.5, 20.6), 1.2), ((19, 11.5), 6, (30, 14.6), 1), ((21, 6), 5.5, (30.5, 6.8), .6)],
                 [(-32, 14.6, .3), (-24, 20.4, 1.3), (-13, 25.6, 1.6), (-2, 28, 1.5), (7, 27, .3)],
                 bottom=[(17.5, -8), (12, -15.6), (5, -20.6), (-3, -23.2), (-12, -23.4), (-22, -21.2), (-29.4, -15.8), (-33.4, -8.6)])
    elif name == "hurt":
        lash = np.maximum(c.stroke([(-26, -3.6, 3), (-16, .4, 5), (-4, 4.6, 5.8), (8, 9.4, 5.4), (20, 15.6, .6)]),
                          c.stroke([(-26, -4, 3), (-15, -6.6, 4), (-4, -9.8, 4), (7, -13.6, 3), (15, -17, .5)]))
        lash = np.maximum(lash, spikes(c, [((8, 8), 5, (24, 9), 1)]))
        lash_colour(c, lash)
        c.over(CREASE, .7 * c.stroke([(-33, 3, .3), (-32, -3, 1.4), (-33, -9.5, .3)]))
    return c.done(), np.dstack([c.shrink(c.hole), c.shrink(c.shade), np.zeros((c.h, c.w)), np.ones((c.h, c.w))])


# ------------------------------------------------------------------ brows
BROW_LINES = {
    "neutral": [(-43, 57.6, 1), (-34, 60.2, 4), (-22, 61, 5), (-8, 59, 5.2), (4, 54.8, 3.8), (16.5, 47.8, .4)],
    "happy": [(-42, 61, 1), (-33, 65.4, 4), (-21, 67.6, 5), (-8, 66.4, 5.2), (4, 62, 3.8), (16, 54, .4)],
    "angry": [(-41, 45.4, 3), (-32, 49.8, 6), (-20, 55, 6.4), (-7, 59, 5.8), (5, 59.4, 4), (17, 55.6, .4)],
    "hurt": [(-42, 63.6, 2.4), (-32, 62.6, 5), (-20, 59.4, 5.6), (-7, 55, 5), (5, 50.4, 3.4), (15, 46, .4)],
}


def brow(name):
    c = Cell(512, 256, -50, 30, 36, 76)
    m = c.stroke(BROW_LINES[name])
    c.over(BROW, m)
    c.tint(BROW_TIP, .7 * step(-8, 14, c.u) * (m > 0))
    return c.done()


# ------------------------------------------------------------------ mouths
def cavity(c, pts, tongue, teeth=0., line=1.5):
    s = smooth(pts, closed=True)
    m = c.poly(s)
    c.over("7E332F", m)
    c.tint("5C2220", .7 * m * step(-1, 5, c.z))
    if tongue:
        tu, tz, a, b = tongue
        c.tint("E07F74", m * step(1.06, .94, np.hypot((c.u - tu) / a, (c.z - tz) / b)))
    if teeth:
        top = np.array([s[:, 1][abs(s[:, 0] - x) < 1.2].max() if (abs(s[:, 0] - x) < 1.2).any() else 99 for x in np.linspace(-26, 26, 105)])
        t = np.interp(c.u, np.linspace(-26, 26, 105), top)
        c.tint("FBF5EE", m * step(t - teeth - .15, t - teeth + .15, c.z))
    c.over(LINE, c.stroke([(*p, line) for p in np.vstack([s[::6], s[:1]])], n=4))


def lower_lip(c, z, w=5.5):
    c.over("DE8C7B", .55 * c.stroke([(-w, z + .5, .3), (0, z, 1.5), (w, z + .5, .3)]))


def mouth(name):
    c = Cell(512, 512, -27, 27, -30, 24)
    if name == "neutral":
        c.over(LINE, c.stroke([(-8.5, -1.2, 1.5), (-4, -1.2, 1.9), (0, -1.2, 2), (4, -1.2, 1.9), (8.5, -1.2, 1.5)]))
    elif name == "smile":
        c.over(LINE, c.stroke([(-16.5, 2.4, .5), (-15, .8, 1.3), (-8, -1.8, 1.7), (0, -2.6, 1.9), (8, -1.8, 1.7), (15, .8, 1.3), (16.5, 2.4, .5)]))
        lower_lip(c, -8.4)
    elif name == "happy":
        cavity(c, [(-15.5, 4), (-8, 2.6), (0, 2.1), (8, 2.6), (15.5, 4), (13, -4), (7, -10.6), (0, -12.8), (-7, -10.6), (-13, -4)], (0, -12.5, 9, 6), 3.)
    elif name == "angry":
        c.over(LINE, c.stroke([(-13.5, -5.6, .6), (-7.5, -1.4, 1.9), (0, -.2, 2.2), (7.5, -1.4, 1.9), (13.5, -5.6, .6)]))
        lower_lip(c, -7.6, 4.5)
    elif name == "hurt":
        s = smooth([(-12, 3), (-5, 4.4), (0, 3.6), (5, 4.4), (12, 3), (13.4, -2), (11.4, -6.4), (4, -5.4), (0, -5.9), (-4, -5.4), (-11.4, -6.4), (-13.4, -2)], closed=True)
        m = c.poly(s)
        c.over("FBF5EE", m)
        c.tint("D9C7C2", m * .8 * step(1, 4.5, c.z))
        g = np.exp(-((c.z + 1.1 + .4 * np.cos(c.u * .5)) / .42) ** 2)
        for x in (-8.4, -4.2, 0, 4.2, 8.4):
            g = np.maximum(g, .45 * np.exp(-((c.u - x) / .3) ** 2))
        c.tint("9A5B50", m * g)
        c.over(LINE, c.stroke([(*p, 1.6) for p in np.vstack([s[::6], s[:1]])], n=4))
    elif name == "talk_a":
        cavity(c, [(-9.5, 1.6), (-5, 2.8), (0, 2.6), (5, 2.8), (9.5, 1.6), (7.4, -4.6), (0, -7.8), (-7.4, -4.6)], (0, -7.6, 5.6, 3.6), 1.7)
    elif name == "talk_o":
        cavity(c, [(-5.4, -1.6), (-3.8, 2.8), (0, 4.2), (3.8, 2.8), (5.4, -1.6), (3.8, -6.2), (0, -7.8), (-3.8, -6.2)], (0, -8, 3.6, 3))
    elif name == "talk_e":
        cavity(c, [(-14, 2.2), (-7, 1.8), (0, 1.5), (7, 1.8), (14, 2.2), (10.5, -3), (4.5, -5), (0, -5.3), (-4.5, -5), (-10.5, -3)], (0, -5.8, 6, 2.2), 2.)
    return c.done()


def sheet(cols, rows, w, h, cells):
    a = np.zeros((rows * h, cols * w, 4))
    a[..., :3] = rgb(LASH)
    for (x, y), c in cells.items():
        a[y * h:(y + 1) * h, x * w:(x + 1) * w] = c
    return Image.fromarray((a * 255 + .5).astype(np.uint8), "RGBA")


if __name__ == "__main__":
    e = {(i % 4, i // 4 * 2 + r): eye(n, s) for i, n in enumerate(EYES) for r, s in enumerate("LR")}
    sheet(4, 4, 512, 512, {k: v[0] for k, v in e.items()}).save(OUT / "mage_eyes.png")
    mask = np.asarray(sheet(4, 4, 512, 512, {k: v[1] for k, v in e.items()})).copy()
    mask[mask[..., 3] == 0] = 0
    Image.fromarray(mask[..., :3], "RGB").save(OUT / "mage_eyes_mask.png")
    Image.fromarray((iris() * 255 + .5).astype(np.uint8), "RGBA").save(OUT / "mage_iris.png")
    sheet(4, 1, 512, 256, {(i, 0): brow(n) for i, n in enumerate(BROWS)}).save(OUT / "mage_brows.png")
    sheet(4, 2, 512, 512, {(i % 4, i // 4): mouth(n) for i, n in enumerate(MOUTHS)}).save(OUT / "mage_mouth.png")
    print("ok")
