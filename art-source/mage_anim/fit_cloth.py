"""Finds bones that move the robe like the simulated cloth did. Plain Python with numpy.

    python3 fit_cloth.py sims_folder out.npz [skirt_columns skirt_rows cape_columns cape_rows]

Reads the takes saved by sim_take.py, turns every loop into one clean pass, then searches for the bone movements
and the weights (at most 4 per point) that come closest to the cloth in all movements together.
"""
import sys

import numpy as np

IN, OUT = sys.argv[1:3]
SIZE = [int(x) for x in sys.argv[3:7]] or [10, 3, 5, 3]
MOVES = ["Idle", "Walk", "Jog", "Attack", "Spell", "Hurt", "Death"]
FIXED = dict(skirt=["DEF-hips", "DEF-spine.001"], cape=["DEF-spine.003", "DEF-spine.002", "DEF-shoulder.L", "DEF-shoulder.R", "DEF-upper_arm.L", "DEF-upper_arm.R"])
FLOOR = .007
rest = np.load(IN + "/rest.npz")
names = list(rest["bones"])
bind = rest["rest"]


def one_pass(X, n):
    """Average the repeats of a loop, then spread the last bit of mismatch over the whole loop."""
    K = (len(X) - 1) // n
    P = np.stack([X[k * n:(k + 1) * n + 1] for k in range(K)]).mean(0)
    t = np.linspace(-.5, .5, n + 1).reshape(-1, *[1] * (X.ndim - 1))
    return (P - (P[-1] - P[0]) * t)[:n]


takes = {}
for m in MOVES:
    d = np.load(f"{IN}/{m}.npz")
    n, once = int(d["n"]), m == "Death"
    takes[m] = {k: (np.concatenate([d[k][:n]]) if once else one_pass(d[k].astype(float), n)) for k in ("skirt", "cape")}
    M = d["pose"].astype(float)
    order = [list(d["bones"]).index(b) for b in names if b in list(d["bones"])]
    have = [b for b in names if b in list(d["bones"])]
    M = M[:n] if once else M[-1 - n:-1]                  # body and hips repeat exactly
    takes[m]["bone"] = {b: M[:, i] @ np.linalg.inv(bind[names.index(b)]) for b, i in zip(have, order) if b in sum(FIXED.values(), [])}


runs = [(len(takes[m]["skirt"]), int(m != "Death")) for m in MOVES]


def rigid(p, q, w, calm=.12):
    """Best turn and shift per frame that carries points p onto q (q already holds the weight): p (V,3), q (F,V,3), w (V)."""
    W = (w * w).sum()
    pc, qc = (w * w) @ p / W, np.einsum("v,fvc->fc", w, q) / W
    H = np.einsum("v,vi,fvj->fij", w, p - pc, q - w[None, :, None] * qc[:, None])
    k = calm * np.trace(np.einsum("v,vi,vj->ij", w * w, p - pc, p - pc))
    R, i = np.zeros((len(q), 3, 3)), 0
    for n, loop in runs:                 # each frame leans towards the one before, so flat patches cannot flip
        before = None
        for f in list(range(i + n - 6, i + n)) * loop + list(range(i, i + n)):
            U, _, Vt = np.linalg.svd(H[f] + (k * before.T if before is not None else 0))
            before = R[f] = Vt.T @ np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]) @ U.T
        i += n
    T = np.repeat(np.eye(4)[None], len(q), 0)
    T[:, :3, :3], T[:, :3, 3] = R, qc - np.einsum("fij,j->fi", R, pc)
    return T


def nnls_sum1(G, c, keep=4):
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


def fit(kind, cols, rows, rounds=14, tie=.02, steady=.22):
    V = rest[kind]
    n = len(V)
    Y = np.concatenate([takes[m][kind] for m in MOVES])
    Y[..., 2] = np.maximum(Y[..., 2], FLOOR)
    fixed = [np.concatenate([takes[m]["bone"][b] for m in MOVES]) for b in FIXED[kind]]
    # start: a grid of bones hanging down, columns around the body, rows from top to hem
    top, low = (1.02, V[:, 2].min()) if kind == "skirt" else (1.24, V[:, 2].min())
    if kind == "skirt":
        around = (np.degrees(np.arctan2(V[:, 0], -(V[:, 1] - .03))) + 180 / cols) % 360 * cols / 360
        seat = [(360 * i / cols) for i in range(cols)]
    else:
        wide = V[:, 0] / np.interp(V[:, 2], [low, 1.24], [np.abs(V[V[:, 2] < low + .1][:, 0]).max(), .40])
        around = np.clip((wide + 1) / 2, 0, .9999) * cols
    down = np.clip((top - V[:, 2]) / (top - low), 0, .9999) * rows
    group = np.minimum(around.astype(int), cols - 1) * rows + down.astype(int)
    free = cols * rows
    B = free + len(fixed)
    W = np.zeros((n, B))
    W[np.arange(n), group] = 1
    P = np.concatenate([V, np.ones((n, 1))], 1)
    T = np.zeros((B, len(Y), 4, 4))
    for i, f in enumerate(fixed):
        T[free + i] = f
    for b in range(free):
        w = (group == b).astype(float)
        if w.sum() < 3:
            w = np.exp(-np.linalg.norm(V - V[np.argmin(np.abs(group - b))], axis=1) / .05)
        T[b] = rigid(V, Y * w[None, :, None], w)
    E = rest[kind + "_edges"]
    near = np.zeros((n, n))
    near[E[:, 0], E[:, 1]] = near[E[:, 1], E[:, 0]] = 1
    near /= np.maximum(near.sum(1, keepdims=True), 1)
    seatpt = np.array([V[group == b].mean(0) if (group == b).any() else V.mean(0) for b in range(free)])
    patch = [np.argsort(np.linalg.norm(V - s, axis=1))[:14] for s in seatpt]
    allow = np.linalg.norm(V[:, None] - seatpt[None], axis=2) < (.42 if kind == "skirt" else .45)
    allow = np.concatenate([allow, np.ones((n, len(fixed)), bool)], 1)
    move = lambda: np.einsum("bfij,vj->bfvi", T[:, :, :3], P)
    for r in range(rounds):
        X = move()
        soft = near @ W
        for v in range(n):
            on = np.nonzero(allow[v])[0]
            A = X[on, :, v].reshape(len(on), -1)
            lam = tie * tie * A.shape[1] / 3 * (.35 if r > rounds - 4 else 1)
            G, c = A @ A.T, A @ Y[:, v].reshape(-1)
            s = 1 / A.shape[1]
            W[v] = 0
            W[v, on] = nnls_sum1(G * s + np.eye(len(on)) * lam * s * .06, c * s + soft[v, on] * lam * s * .06)
        S = np.einsum("vb,bfvi->fvi", W, X)
        for b in range(free):
            w = W[:, b]
            if (w > .02).sum() < 3:
                continue
            mine = np.einsum("v,fvi->fvi", w, X[b])
            q = Y - S + mine
            # its own patch of cloth always has a small say, so a bone never spins freely
            own = patch[b]
            T[b] = rigid(np.concatenate([V, V[own]]), np.concatenate([q, steady * Y[:, own]], 1), np.concatenate([w, np.full(len(own), steady)]))
            X[b] = np.einsum("fij,vj->fvi", T[b][:, :3], P)
            S = S - mine + np.einsum("v,fvi->fvi", w, X[b])
    e = np.linalg.norm(np.einsum("vb,bfvi->fvi", W, move()) - Y, axis=2) * 1000
    at, out = 0, []
    for m in MOVES:
        k = len(takes[m][kind])
        out.append(f"{m} {e[at:at + k].mean():.1f}/{np.percentile(e[at:at + k], 99):.0f}")
        at += k
    print("FIT", kind, cols, "x", rows, "=", free, "bones | miss mm mean/worst 1%:", ", ".join(out), "| unused", int((W[:, :free].max(0) < .05).sum()))
    return W, T[:free], seatpt, group


if __name__ == "__main__":
    res = {}
    for kind, c, r in (("skirt", *SIZE[:2]), ("cape", *SIZE[2:4])):
        W, T, seat, group = fit(kind, c, r)
        res.update({kind + "_w": W, kind + "_t": T, kind + "_seat": seat, kind + "_size": (c, r), kind + "_fixed": np.array(FIXED[kind])})
    np.savez_compressed(OUT, moves=np.array(MOVES), length=[len(takes[m]["skirt"]) for m in MOVES], **res)
