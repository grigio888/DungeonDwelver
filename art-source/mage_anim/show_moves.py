"""Pictures of the installed animations. Background Blender. args: out_folder "Idle:fl,side" ... [--install] [--count=8]"""
import sys
import time
import bpy
HERE = "/var/home/ps5/Desktop/testing/art-source/mage_anim/"
a = sys.argv[sys.argv.index("--") + 1:]
g, lk = {}, {}
exec(open(HERE + "install_moves.py").read(), g)
exec(open(HERE + "look.py").read(), lk)
if "--install" in a:
    print("INSTALLED", g["install"]())
    q = {}
    exec(open(HERE + "hide_lining.py").read(), q)
    print("INSTALLED lining", q["fix"]())
N = next((int(x[8:]) for x in a if x.startswith("--count=")), 8)
if "--paint" in a:
    q, z = {}, {}
    exec(open(HERE + "hide_lining.py").read(), q)
    print("INSTALLED lining", q["fix"]())
    exec(open(HERE + "paint_lining.py").read(), z)
    print("INSTALLED paint", z["paint"]())
lk["stage"]()
sc = bpy.context.scene
for x in a[1:]:
    if x.startswith("--"):
        continue
    m, v = x.split(":")
    g["show"](m)
    ac = bpy.data.actions["Mage_" + m]
    span = 72 if m == "Death" else ac.frame_end - 1
    at = [1 + round(k * span / N) for k in range(N)] if len(v.split("@")) < 2 else [int(f) for f in v.split("@")[1].split("+")]
    t = time.time()
    for k, f in enumerate(at):
        sc.frame_set(f)
        lk["shot"](v.split("@")[0].split(","), f"{a[0]}/{m}_{k}")
    print("SHOWN", m, at, round(time.time() - t, 1), "s")
