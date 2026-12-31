"""Step 3b: a skeleton of about 60 bones that moves the light mesh like the original. Plain Python with numpy.

    python3 fit.py work_folder ["HAIR=3" ...]        -> work/fit.npz

The body keeps its bones. Fingers, hat, hair, skirt and cape get few new ones: their movement and the weights (at most 4
per point) are searched so that all movements together come closest to the recorded ones.
"""
import sys

import numpy as np

W = sys.argv[1]
MOVES = dict(Idle=1., Walk=3., Jog=4., Attack=1.5, Spell=1., Hurt=1.5, Death=.6)          # how much each movement counts
KEEP = {"root": "Root", "DEF-hips": "Hips", "DEF-spine.001": "Spine", "DEF-spine.002": "Chest", "DEF-spine.003": "UpperChest", "DEF-neck": "Neck", "DEF-head": "Head"}
for s in "LR":
    KEEP.update({f"DEF-{a}.{s}": f"{b}.{s}" for a, b in dict(shoulder="Shoulder", upper_arm="UpperArm", forearm="LowerArm", hand="Hand", thigh="Thigh", shin="Shin", foot="Foot", toe="Toes").items()})
SKIRT, CAPE, HAIR, BRIM = (8, 2), (3, 2), 4, 1                                             # columns and rows of cloth bones, hair bones, hat brim bones
for a in sys.argv[2:]:
    exec(a)
b, rec = np.load(W + "/bind.npz"), {m: np.load(f"{W}/rec_{m}.npz") for m in MOVES}
names = list(rec["Idle"]["names"])
rest = rec["Idle"]["rest"]
runs = [(len(rec[m]["bones"]), m != "Death") for m in MOVES]
frame_w = np.concatenate([np.full(n, MOVES[m] ** .5) for (n, _), m in zip(runs, MOVES)]).astype(np.float32)
bones = np.concatenate([rec[m]["bones"] for m in MOVES]) @ np.linalg.inv(rest)                # what each bone does to a point at rest
bone = {n: bones[:, i] for i, n in enumerate(names)}
PARTS = ("body", "robe", "hair", "hat", "boots", "face")


def target(k):
    P = np.concatenate([rec[m]["p_" + k] for m in MOVES])
    t = P[:, b[k + "_tri"]]                          # frames, points, 3, xyz
    n = np.cross(t[:, :, 1] - t[:, :, 0], t[:, :, 2] - t[:, :, 0])
    n /= np.maximum(np.linalg.norm(n, axis=2, keepdims=True), 1e-9)
    return (np.einsum("fvki,vk->fvi", t, b[k + "_bar"]) + n * b[k + "_off"][None, :, None]).astype(np.float32)


def rigid(p, q, w, calm=.05):
    """Best turn and shift per frame that carries points p onto q (q already holds the weight)."""
    W2 = (w * w).sum()
    pc, qc = (w * w) @ p / W2, np.einsum("v,fvc->fc", w, q) / W2
    H = np.einsum("v,vi,fvj->fij", w, p - pc, q - w[None, :, None] * qc[:, None])
    k = calm * np.trace(np.einsum("v,vi,vj->ij", w * w, p - pc, p - pc))
    R, i = np.zeros((len(q), 3, 3)), 0
    for n, loop in runs:                              # each frame leans towards the one before, so flat patches cannot flip
        before = None
        for f in list(range(i + n - 6, i + n)) * loop + list(range(i, i + n)):
            U, _, Vt = np.linalg.svd(H[f] + (k * before.T if before is not None else 0))
            before = R[f] = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
        i += n
    T = np.repeat(np.eye(4)[None], len(q), 0)
    T[:, :3, :3], T[:, :3, 3] = R, qc - np.einsum("fij,j->fi", R, pc)
    return T


def best(G, c, keep=4):
    """Smallest w'Gw - 2c'w with w >= 0, sum 1 and at most `keep` parts."""
    on = np.arange(len(c))
    while True:
        k = len(on)
        A = np.zeros((k + 1, k + 1))
        A[:k, :k] = G[np.ix_(on, on)] + np.eye(k) * 1e-9
        A[k, :k] = A[:k, k] = 1
        w = np.linalg.solve(A, np.append(c[on], 1))[:k]
        if k > 1 and (w.min() < 0 or k > keep):
            on = np.delete(on, np.argmin(w))
            continue
        out = np.zeros(len(c))
        out[on] = w
        return out


def solve(V, Y, E, fixed, group, reach, rounds=12, tie=.012, steady=.15, seat=None, nudge=None):
    """fixed: bones that move as given. group: first guess, which new bone holds each point (-1: none)."""
    n, free = len(V), int(group.max()) + 1
    P = np.concatenate([V, np.ones((n, 1))], 1)
    B = free + len(fixed)
    T = np.zeros((B, len(Y), 4, 4))
    for i, f in enumerate(fixed):
        T[free + i] = f
    centre = np.array([V[group == i].mean(0) for i in range(free)]) if seat is None else seat
    patch = [np.argsort(np.linalg.norm(V - c, axis=1))[:14] for c in centre]
    w = np.zeros((n, B))
    for i in range(free):
        w[group == i, i] = 1
        T[i] = rigid(V, Y * (group == i)[None, :, None], (group == i).astype(float))
    near = np.zeros((n, n), np.float32)
    near[E[:, 0], E[:, 1]] = near[E[:, 1], E[:, 0]] = 1
    near /= np.maximum(near.sum(1, keepdims=True), 1)
    allow = np.concatenate([np.linalg.norm(V[:, None] - centre[None], axis=2) < reach, np.ones((n, len(fixed)), bool)], 1)
    move = lambda i: np.einsum("fij,vj->fvi", T[i][:, :3], P).astype(np.float32)
    X = np.stack([move(i) for i in range(B)])
    fw = frame_w[:, None, None]
    aim = Y
    for r in range(rounds):
        if nudge and r > 4 and r % 2:
            Y = aim + nudge(np.einsum("vb,bfvi->fvi", w, X, optimize=True))
        soft = near @ w
        S = (X[:, ::2] * fw[None, ::2]).transpose(2, 0, 1, 3).reshape(n, B, -1)
        t = (Y[::2] * fw[::2]).transpose(1, 0, 2).reshape(n, -1)
        lam = tie * tie * S.shape[2] / 3 * (.35 if r > rounds - 4 else 1) * .06
        G, c = np.einsum("vbk,vck->vbc", S, S, optimize=True), np.einsum("vbk,vk->vb", S, t)
        for v in range(n):
            on = np.nonzero(allow[v])[0]
            s = 1 / S.shape[2]
            w[v] = 0
            w[v, on] = best(G[v][np.ix_(on, on)].astype(float) * s + np.eye(len(on)) * lam * s, c[v, on] * s + soft[v, on] * lam * s)
        del S, G
        if r == rounds - 1:
            break
        all_ = np.einsum("vb,bfvi->fvi", w, X, optimize=True)
        for i in range(free):
            if (w[:, i] > .02).sum() < 3:
                continue
            mine = X[i] * w[None, :, i, None]
            own = patch[i]
            T[i] = rigid(np.concatenate([V, V[own]]), np.concatenate([Y - all_ + mine, steady * Y[:, own]], 1), np.concatenate([w[:, i], np.full(len(own), steady)]))
            X[i] = move(i)
            all_ = all_ - mine + X[i] * w[None, :, i, None]
    return T[:free], w, np.einsum("vb,bfvi->fvi", w, X, optimize=True)


def say(what, Z, Y):
    d, i, t = np.linalg.norm(Z - Y, axis=2) * 1000, 0, []
    for (n, _), m in zip(runs, MOVES):
        q = d[i:i + n]
        t.append(f"{m} {q.mean():.1f}/{np.percentile(q, 95):.0f}/{q.max():.0f}")
        i += n
    print("FIT", what, "| mm mean/95%/worst |", ", ".join(t), flush=True)


def clusters(V, Y, n, inv):
    """Points that move alike (seen from the bone that carries them) make one group."""
    L = np.einsum("fij,fvj->fvi", inv[:, :3, :3], Y) + inv[:, None, :3, 3]
    D = (L - L.mean(0))[::4].transpose(1, 0, 2).reshape(len(V), -1)
    X = np.concatenate([D / D.shape[1] ** .5 * 3, V * .25], 1)
    c = X[[int(np.argmax(np.linalg.norm(X - X.mean(0), axis=1)))]]
    for _ in range(n - 1):
        c = np.concatenate([c, X[[int(np.argmax(np.min(np.linalg.norm(X[:, None] - c[None], axis=2), 1)))]]])
    for _ in range(40):
        g = np.argmin(np.linalg.norm(X[:, None] - c[None], axis=2), 1)
        c = np.array([X[g == i].mean(0) if (g == i).any() else c[i] for i in range(n)])
    return np.unique(g, return_inverse=True)[1]


bone_list = [(KEEP[n], n) for n in names if n in KEEP]                                        # name, original
moves_ = {KEEP[n]: bone[n] for n in names if n in KEEP}
weights, new = {}, {}                                                                         # part -> {bone: weights}


def put(k, on, bones_, w):
    d = weights.setdefault(k, {})
    for i, n in enumerate(bones_):
        d.setdefault(n, np.zeros(len(b[k + "_v"])))[on] = w[:, i]


def plain(k, on):
    """Original weights, for the points that hang on bones that stay."""
    w = b[k + "_w"][on]
    i = [names.index(n) for n in KEEP]
    w = w[:, i] / np.maximum(w[:, i].sum(1, keepdims=True), 1e-9)
    cut = np.sort(w, 1)[:, -4][:, None]
    w = np.where(w >= cut, w, 0)
    put(k, on, list(KEEP.values()), w / np.maximum(w.sum(1, keepdims=True), 1e-9))


def now(k):
    P = np.concatenate([b[k + "_v"], np.ones((len(b[k + "_v"]), 1))], 1)
    return sum(np.einsum("v,fij,vj->fvi", w, moves_[n][:, :3], P, optimize=True) for n, w in weights[k].items())


Yb = target("body")
V = b["body_v"]
plain("body", np.arange(len(V)))
for s in "LR":
    f = [n for n in names if n.endswith("." + s) and ("DEF-f_" in n or "thumb" in n)]
    w = b["body_w"][:, [names.index(n) for n in f]]
    on = np.nonzero(w.sum(1) > .02)[0]
    kind = np.array([2 if "thumb" in n else 0 if ".01." in n else 1 for n in f])
    g = np.where(w[on].sum(1) > .5, kind[w[on].argmax(1)], -1)
    idx = -np.ones(len(V), int)
    idx[on] = np.arange(len(on))
    E = idx[b["body_edges"]]
    T, ww, Z = solve(V[on], Yb[:, on], E[(E >= 0).all(1)], [bone["DEF-hand." + s]], g, .2)
    nn = [f"Fingers.{s}", f"FingerTips.{s}", f"Thumb.{s}"]
    for i, n in enumerate(nn):
        new[n] = (T[i], "Hand." + s if i != 1 else f"Fingers.{s}", V[on][g == i])
        moves_[n] = T[i]
    for d in weights["body"].values():
        d[on] = 0
    put("body", on, nn + ["Hand." + s], ww)
    say("hand " + s, Z, Yb[:, on])
say("body", now("body"), Yb)
for k in ("boots", "face"):
    plain(k, np.arange(len(b[k + "_v"])))
    say(k, now(k), target(k))

Y, V = target("hat"), b["hat_v"]
f = [n for n in names if "hat_" in n]
w = b["hat_w"][:, [names.index(n) for n in f]]
kind = np.array([0 if "tip.01" in n or "tip.02" in n else 1 if "tip" in n else 2 if "front" in n or BRIM == 1 else 3 for n in f])
T, ww, Z = solve(V, Y, b["hat_edges"], [bone["DEF-hat"]], np.where(w.sum(1) > .5, kind[w.argmax(1)], -1), .5)
nn = ["HatTip.01", "HatTip.02"] + (["HatBrimFront", "HatBrimBack"] if BRIM == 2 else ["HatBrim"] * BRIM)
moves_["Hat"] = bone["DEF-hat"]
new["Hat"] = (bone["DEF-hat"], "Head", V[w.sum(1) < .3])
for i, n in enumerate(nn):
    new[n] = (T[i], "HatTip.01" if i == 1 else "Hat", V[ww[:, i] > .5] if (ww[:, i] > .5).any() else V[ww[:, i] > .2])
    moves_[n] = T[i]
put("hat", np.arange(len(V)), nn + ["Hat"], ww)
say("hat", Z, Y)

Y, V = target("hair"), b["hair_v"]
g = clusters(V, Y, HAIR, np.linalg.inv(bone["DEF-head"]))
T, ww, Z = solve(V, Y, b["hair_edges"], [bone["DEF-head"]], g, .3)
nn = [f"Hair.{i + 1:02d}" for i in range(HAIR)]
for i, n in enumerate(nn):
    new[n] = (T[i], "Head", V[ww[:, i] > .4] if (ww[:, i] > .4).any() else V[g == i])
    moves_[n] = T[i]
put("hair", np.arange(len(V)), nn + ["Head"], ww)
say("hair", Z, Y)

Y, V = target("robe"), b["robe_v"]
Y[..., 2] = np.maximum(Y[..., 2], .006)
sk, ca, strap = b["robe_extra"].T
cloth = np.maximum(np.maximum(sk, ca), strap) > .02
plain("robe", np.nonzero(~cloth)[0])
on = np.nonzero(cloth)[0]
v, isca = V[on], (ca > np.maximum(sk, strap))[on]
idx = -np.ones(len(V), int)
idx[on] = np.arange(len(on))
E = idx[b["robe_edges"]]
E = E[(E >= 0).all(1)]
around = (np.degrees(np.arctan2(v[:, 0], -(v[:, 1] - .03))) + 180 / SKIRT[0]) % 360 * SKIRT[0] / 360
down = lambda top, low, rows: (np.clip((top - v[:, 2]) / (top - low), 0, .9999) * rows).astype(int)
wide = v[:, 0] / np.interp(v[:, 2], [.25, 1.24], [.36, .40])
g = np.where(isca, SKIRT[0] * SKIRT[1] + (np.clip((wide + 1) / 2, 0, .9999) * CAPE[0]).astype(int) * CAPE[1] + down(1.15, .25, CAPE[1]), np.minimum(around.astype(int), SKIRT[0] - 1) * SKIRT[1] + down(.98, .06, SKIRT[1]))
g = np.where((v[:, 2] > np.where(isca, 1.2, 1.02)), -1, g)
fx = ["DEF-hips", "DEF-spine.001", "DEF-spine.002", "DEF-spine.003", "DEF-shoulder.L", "DEF-shoulder.R", "DEF-upper_arm.L", "DEF-upper_arm.R"]
# the skirt has to stay outside of legs and boots wherever the original does
Fr = idx[b["robe_faces"]]
Fr = Fr[(Fr >= 0).all(1)]
skirt = np.nonzero(~isca & (v[:, 2] < .95))[0]
legs = (b["body_v"][:, 2] < .95) & (abs(b["body_v"][:, 0]) < .3)
inside = np.concatenate([now("body")[:, legs], now("boots")], 1).astype(np.float32)
inside0 = np.concatenate([Yb[:, legs], target("boots")], 1)
push = np.zeros_like(Y[:, on])


def normals(P):
    n = np.zeros_like(P)
    c = np.cross(P[Fr[:, 1]] - P[Fr[:, 0]], P[Fr[:, 2]] - P[Fr[:, 0]])
    for i in range(3):
        np.add.at(n, Fr[:, i], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def nudge(Z, margin=.008, most=.05):
    n, worst = 0, 0
    for i in range(len(Z)):
        R, N, R0, N0 = Z[i][skirt], normals(Z[i])[skirt], Y[i, on][skirt], normals(Y[i, on])[skirt]
        D = ((inside[i][:, None] - R[None]) ** 2).sum(2)
        near = np.argpartition(D, 4, axis=1)[:, :4]
        for q in near.T:
            out = ((inside[i] - R[q]) * N[q]).sum(1)
            may = np.maximum(((inside0[i] - R0[q]) * N0[q]).sum(1), -margin)
            need = np.where(D[np.arange(len(q)), q] < .06 ** 2, out - may, 0)
            k = need > 0
            n += k.sum()
            worst = max(worst, need.max())
            top = np.zeros(len(skirt))
            np.maximum.at(top, q[k], need[k])
            push[i, skirt] += N * top[:, None] * .7
    size = np.linalg.norm(push, axis=2, keepdims=True)
    push[:] *= np.minimum(1, most / np.maximum(size, 1e-9))
    print("  pushed", n, "worst mm %.0f" % (worst * 1000), flush=True)
    return push


T, ww, Z = solve(v, Y[:, on], E, [bone[n] for n in fx], g, .45, rounds=26, nudge=nudge)
nn = [f"Skirt{c + 1}.{r + 1:02d}" for c in range(SKIRT[0]) for r in range(SKIRT[1])] + [f"Cape{c + 1}.{r + 1:02d}" for c in range(CAPE[0]) for r in range(CAPE[1])]
for i, n in enumerate(nn):
    up = n[:-2] + "01" if n.endswith("02") else ("Hips" if n[0] == "S" else "UpperChest")
    new[n] = (T[i], up, v[g == i])
    moves_[n] = T[i]
put("robe", on, nn + [KEEP[n] for n in fx], ww)
say("skirt", Z[:, ~isca], Y[:, on][:, ~isca]), say("cape", Z[:, isca], Y[:, on][:, isca]), say("robe", now("robe"), Y)

order = [n for n, _ in bone_list] + list(new)
print("BONES", len(order) + 1, "with the staff socket")
out = {"order": np.array(order), "parents": np.array([({KEEP[n]: KEEP[p] for n, p in zip(names, rec["Idle"]["parents"]) if n in KEEP and p in KEEP}.get(o, "") if o not in new else new[o][1]) for o in order]),
       "moves": np.stack([moves_[o] for o in order]), "runs": np.array([n for n, _ in runs]), "names": np.array(list(MOVES)), "body_rest": np.array([rest[names.index(o)] for _, o in bone_list])}
for o in new:
    out["seat_" + o] = np.array(new[o][2])
for k in PARTS:
    out["w_" + k] = np.stack([weights[k].get(o, np.zeros(len(b[k + "_v"]))) for o in order], 1)
    assert (out["w_" + k] > 1e-4).sum(1).max() <= 4 and abs(out["w_" + k].sum(1) - 1).max() < 1e-3, k
np.savez(W + "/fit.npz", **out) if len(sys.argv) < 3 else None
