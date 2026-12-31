"""Keys of her right arm for the movements where she holds the staff. Background Blender on any mage file. Writes hold_keys.npz."""
import bpy, numpy as np
HERE = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"
g = {}
exec(open(HERE + "moves.py").read(), g)
h = {}
exec(open(HERE + "fix_hand.py").read(), h)
h["once"]("R")
if g["walk"]["SRC"] not in bpy.data.actions:         # newer files: her resting shoulders are in the first frame of Idle
    g["walk"]["SRC"] = "Mage_Idle"
out = {}
for m in g["HOLD"]:
    rows, info = g["cycle"](m)
    names = [b for b in rows[0] if b.endswith(".R") and any(k in b for k in ("shoulder", "arm", "hand", "f_", "thumb"))]
    Q = np.array([[r[b][0] for b in names] for r in rows])
    out[m + "_q"], out["names"] = Q, np.array(names)
    print("HOLD", m, Q.shape, "arm stretched", round(min(info["held"]), 3), round(max(info["held"]), 3), "forearm (heading, up)", info["fore"][0], "fingers", info["fingers"][0], "forearm twist", round(info["twist"][0]), "wrist bend", round(info["wrist"][0]))
out["staff"] = np.array(g["staff_matrix"]())
np.savez(HERE + "hold_keys.npz", moves=np.array(list(g["HOLD"])), **out)
