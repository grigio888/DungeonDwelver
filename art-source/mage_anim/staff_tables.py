# How the staff moves in each animation (read by staff_moves.py). Frame numbers start at 0.


def plan_walk(n, pose):
    """A walking stick: it lands with her left foot, stays put on the ground while she passes it, then swings forward."""
    v, land, off, back = .0338, 24., 39.6, .18
    front = back - v * (off - land)
    out = []
    for i in range(n):
        t = i if i >= land else i + n
        q = dict(STAND)
        hx, hy = -.345, -.14 - .045 * math.cos(2 * math.pi * (t - 25) / n)
        if t <= off:
            y, z = front + v * (t - land), 0.
        else:
            u = (t - off) / (n - off + land)
            h = lambda a, b, s0, s1: (2 * u ** 3 - 3 * u ** 2 + 1) * a + (u ** 3 - 2 * u ** 2 + u) * s0 + (-2 * u ** 3 + 3 * u ** 2) * b + (u ** 3 - u ** 2) * s1
            w = n - off + land
            y, z = h(back, front, v * w * .8, v * w * .8), .05 * math.sin(math.pi * u) ** 1.5
        x = -.388
        U = Vector((hx - x, hy - y, 0))
        U.z = math.sqrt(max(.1, 1 - U.x ** 2 - U.y ** 2))
        q["lean"], q["side"] = math.degrees(math.asin(-U.y)), math.degrees(math.atan2(U.x, U.z))
        R = lean(0, q["side"], q["lean"])
        P = Vector((x, y, z + .004)) + U
        q.update(x=P.x, y=P.y, z=P.z)
        out.append(q)
    return out


def in_chest(pose, q, follow=1.):
    """The staff rides along with her chest."""
    X = [m["DEF-spine.003"].copy() for m in pose]
    mid = Matrix.Translation(sum((x.translation for x in X), Vector()) / len(X)) @ Quaternion(np.mean([list(x.to_quaternion() if x.to_quaternion().dot(X[0].to_quaternion()) > 0 else -x.to_quaternion()) for x in X], 0)).normalized().to_matrix().to_4x4()
    out = []
    for x in X:
        D = x @ mid.inverted()
        r = Quaternion().slerp(D.to_quaternion(), follow).to_matrix()
        P = D @ Vector((q["x"], q["y"], q["z"]))
        U = r @ lean(q["yaw"], q["side"], q["lean"]) @ Vector((0, 0, 1))
        k = dict(q, x=P.x, y=P.y, z=P.z, yaw=0, lean=math.degrees(math.asin(-U.y)), side=math.degrees(math.atan2(U.x, U.z)))
        out.append(k)
    return out


HUG = dict(x=-.13, y=-.235, z=1.14, side=-47, lean=-4, L=1, at=.83, px=-.6, py=.5, pz=-1, qx=.5, qy=.5, qz=-1)


def plan_jog(n, pose):
    """Hugged across the chest with both hands, crystal above her right shoulder."""
    return in_chest(pose, dict(STAND, **HUG))


def plan_attack(n, pose):
    """Lifts the staff over her right shoulder, steps in and brings the crystal down in front of her."""
    return keyed([
        (3, dict(x=-.37, y=-.17, z=1.12, lean=-14, side=-19)),
        (7, dict(x=-.43, y=.02, z=1.42, lean=-48, side=-14, yaw=0, px=-1, py=.3, pz=-.6)),
        (9, dict(x=-.44, y=-.06, z=1.45, lean=-40, side=-6)),
        (11, dict(x=-.38, y=-.35, z=1.38, lean=35, side=6, yaw=8, px=-1, py=.3, pz=-.6)),
        (12.4, dict(x=-.26, y=-.40, z=1.30, lean=84, side=6, yaw=16)),
        (14, dict(x=-.25, y=-.40, z=1.22, lean=102, side=0, yaw=17, px=-.8, py=.6, pz=-1)),
        (18, dict(x=-.25, y=-.39, z=1.20, lean=100, side=0, yaw=17)),
        (23, dict(x=-.30, y=-.32, z=1.12, lean=45, side=8, yaw=10)),
        (28, dict(x=-.30, y=-.23, z=1.03, lean=6, side=2, yaw=0, px=STAND["px"], py=STAND["py"], pz=STAND["pz"])),
        (30, dict(x=STAND["x"], y=STAND["y"], z=STAND["z"], lean=0, side=STAND["side"])),
    ], n, False)


def plan_spell(n, pose):
    """Draws the staff back, raises it high, then points the crystal forward."""
    return keyed([
        (5, dict(x=-.30, y=-.29, z=1.04, lean=0, side=-1)),
        (13, dict(x=-.32, y=-.31, z=1.04, lean=2, side=-5)), (24, dict(x=-.32, y=-.325, z=1.05, lean=4, side=-6)),
        (28, dict(x=-.39, y=-.31, z=1.24, lean=2, side=-3, open=30)),
        (31, dict(x=-.42, y=-.22, z=1.44, side=4, open=43)),
        (33, dict(x=-.44, y=-.15, z=1.53, lean=-2, side=22, open=42, px=-1, py=.1, pz=-.7)),
        (35, dict(x=-.44, y=-.14, z=1.54, lean=-8, side=23, open=42)),
        (39, dict(x=-.30, y=-.37, z=1.31, lean=84, side=0, yaw=13, open=22, px=-.5, py=.2, pz=-1)),
        (42, dict(lean=80, open=6)), (45, dict(open=0)),
        (47, dict(x=-.29, y=-.36, z=1.32, lean=80, side=0, yaw=13)),
        (54, dict(x=-.32, y=-.30, z=1.08, lean=22, side=9, yaw=5)),
        (59, dict(x=STAND["x"], y=STAND["y"], z=STAND["z"], lean=0, side=STAND["side"], yaw=0, px=STAND["px"], py=STAND["py"], pz=STAND["pz"])),
    ], n, False)


def plan_hurt(n, pose):
    """Pulls the staff in against her chest and holds on to it with both hands."""
    far = [dict(STAND) for _ in range(n)]
    near = [dict(STAND, **HUG) for _ in range(n)]
    X = B["DEF-spine.003"].matrix_local.inverted()
    for m, q in zip(pose, near):                      # as close to the chest as when she stands straight
        D = m["DEF-spine.003"] @ X
        P, U = D @ Vector((q["x"], q["y"] + .01, q["z"])), D.to_3x3() @ lean(0, q["side"], q["lean"]) @ Vector((0, 0, 1))
        q.update(x=P.x, y=P.y, z=P.z, lean=math.degrees(math.asin(-U.y)), side=math.degrees(math.atan2(U.x, U.z)))
    w = pchip([0., 1., 4., 8., 18., 27., n], [0., .07, .62, 1., 1., 0., 0.], np.arange(float(n)))
    l = pchip([0., 3., 8., 16., 21., n], [0., 0., 1., 1., 0., 0.], np.arange(float(n)))
    out = [dict({k: f[k] * (1 - w[i]) + c[k] * w[i] for k in f}, L=float(l[i]), at=HUG["at"], R=1) for i, (f, c) in enumerate(zip(far, near))]
    for i, q in enumerate(out):                       # the staff's foot swings round the hem, not through it
        o = 4 * w[i] * (1 - w[i])
        q["lean"] -= 13 * o
        q["y"] -= (.02 if i < 12 else .05) * o
    return out


LET_GO = 39


def plan_death(n, pose):
    """Leans on the staff as her knees give way, her hand slips down it, and it topples beside her."""
    F = matrix(dict(STAND), 180) @ FOOT
    K = dict(fx=[(0, F.x), (4, F.x - .01), (12, -.36), (n, -.36)], fy=[(0, F.y), (4, F.y - .01), (12, -.375), (n, -.375)], fz=[(0, F.z), (4, F.z + .004), (8, .045), (12, .002), (n, .002)],
             side=[(0, STAND["side"]), (5, 2), (12, -2), (21, 0), (27, 6), (32, 13), (38, 19), (n, 19)], lean=[(0, 0), (5, -4), (12, -1), (21, 1), (28, -2), (38, 0), (n, 0)],
             hz=[(0, S0), (5, S0), (9, S0 - .02), (13, .93), (17, .86), (21, .80), (25, .72), (30, .67), (38, .65), (n, .62)],
             R=[(0, 1), (LET_GO, 1), (LET_GO + 5, 0), (n, 0)])
    out = [dict(STAND) for _ in range(n)]
    for k, v in K.items():
        y = pchip([float(a) for a, _ in v], [float(b) for _, b in v], np.arange(float(n)))
        for i in range(n):
            out[i][k] = float(y[i])
    for i, q in enumerate(out):
        q["slide"] = True
        if i >= LET_GO:
            q["free"] = True
    return out


def topple(q, spin, M):
    """From LET_GO on the staff is a loose rod: it tips over its foot, lands, bounces a little and rolls to rest."""
    U = M[LET_GO].to_3x3() @ Vector((0, 0, 1))
    V = M[LET_GO - 1].to_3x3() @ Vector((0, 0, 1))
    tip, speed, az = U.angle(Vector((0, 0, 1))), U.angle(V), math.atan2(U.y, U.x)
    end_az, foot = math.radians(-20), Vector((q[LET_GO]["fx"], q[LET_GO]["fy"], 0))
    s0 = spin[LET_GO]
    mid = SV.mean(0)
    base = lambda a, t: Matrix.Rotation(a, 3, "Z") @ Matrix.Rotation(t, 3, "Y")

    def rest(a, s):
        """Tip angle at which the crown touches the ground, and how high the middle lies then."""
        for t in np.radians(np.arange(75, 97, .25)):
            z = (np.array(base(a, t) @ Matrix.Rotation(s, 3, "Z")) @ SV.T)[2]
            if z[SV[:, 2] > .9].min() <= z[SV[:, 2] < .3].min():
                break
        return t, float(np.array(base(a, t) @ Matrix.Rotation(s, 3, "Z"))[2] @ mid - z.min())
    s00 = math.radians(s0) + az                      # turn that belongs to this way of writing the pose
    R0 = M[LET_GO].to_3x3()
    s00 = (base(az, tip).transposed() @ R0).to_euler("XYZ").z
    turns = np.radians(np.arange(-90, 91, 5))
    high = [rest(end_az, s00 + d)[1] for d in turns]
    low = [i for i in range(1, len(turns) - 1) if high[i] <= high[i - 1] and high[i] <= high[i + 1]] or [int(np.argmin(high))]
    roll = float(turns[min(low, key=lambda i: abs(turns[i]))])
    stop, k = rest(end_az, s00)[0], 9.81 / 24 ** 2 * 1.15
    out, t, w, hit = list(M[:LET_GO + 1]), tip, max(speed, .006), None
    for i in range(LET_GO + 1, len(M)):
        for _ in range(20):
            w += k * math.sin(t) / 20
            t += w / 20
            if t > stop:
                t, w, hit = stop, -w * .24 if w > .01 else 0., hit or i
        e = min(1., (t - tip) / (stop - tip))
        r = 0. if hit is None else 1 - math.exp(-(i - hit) / 4.) * math.cos((i - hit) / 2.6)
        a, s = az + (end_az - az) * e ** .6, s00 + roll * r
        T = t if r == 0 else min(t, rest(a, s)[0]) if i - hit < 26 else rest(a, s00 + roll)[0]
        R = base(a, T) @ Matrix.Rotation(s, 3, "Z")
        p = foot - R @ FOOT
        p.z = -float((np.array(R) @ SV.T)[2].min()) + .001
        out.append(Matrix.Translation(p) @ R.to_4x4())
    print("   staff lands at frame", hit + 1, "tip deg", round(math.degrees(stop)), "rolls deg", round(math.degrees(roll)), "crystal end", [round(x, 2) for x in out[-1] @ Vector((0, 0, 1.45))])
    return out
