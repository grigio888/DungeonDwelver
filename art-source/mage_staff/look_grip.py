"""Close pictures of the hand holding the staff in the rest pose. args: out folder"""
import bpy, json, sys, math
from mathutils import Matrix, Quaternion, Vector
D=sys.argv[-1]; H="/var/home/ps5/Desktop/testing/art-source/mage_staff/"; lk={}
exec(open("/var/home/ps5/Desktop/testing/art-source/mage_anim/look.py").read(),lk)
g=json.load(open(H+"grip.json")); rig=bpy.data.objects["Mage_Rig"]
h={}; exec(open("/var/home/ps5/Desktop/testing/art-source/mage_anim/fix_hand.py").read(),h)
if abs(rig.data.bones["DEF-f_pinky.01.R"].head_local.x+.605)>.002: h["repair"]("R")
rig.animation_data.action=None
for p in rig.pose.bones: p.matrix_basis=Matrix()
for n,q in g["turns"].items(): p=rig.pose.bones[n]; p.rotation_mode="QUATERNION"; p.rotation_quaternion=Quaternion(q)
lk["stage"](420); s=bpy.data.objects["magic crystal staff 3d model"]
with bpy.data.libraries.load(H+"staff.blend") as (a,b): b.meshes=["Mage_Staff"]
s.data=b.meshes[0]; s.hide_render=False; s.parent=None
u,w=Vector(g["axis"]),Vector(g["shaft_way"])
s.matrix_world=rig.matrix_world@Matrix.Translation(Vector(g["point"]))@w.rotation_difference(u).to_matrix().to_4x4()@Matrix.Translation(-Vector(g["shaft_point"]))
bpy.data.objects["_ground"].hide_render=True
V=lk["VIEWS"]; c=Vector((-.62,.02,1.32))
for n,d in dict(a=(-.2,-.5,-1),b=(-1,-.1,-.25),c=(0,-1,.1),d=(.1,.1,1),e=(-.3,1,-.2),f=(.8,-.3,-.8)).items():
    V[n]=(tuple(c+Vector(d).normalized()*1.2),tuple(c),190)
lk["shot"](list("abcdef"),D+"/g")
