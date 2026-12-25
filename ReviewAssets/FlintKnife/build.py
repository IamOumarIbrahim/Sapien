import sys, os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from lib import *
V=Vector
Z=0.019
# handle (x<0) lashed around the blade tang
xs=[-0.13+0.155*k/30 for k in range(31)]
limb("Pole_Grip", [V((x,0.002*math.sin(x*30),Z)) for x in xs], [0.0175+0.003*math.cos((k/30)*7)-(0.003 if k in (0,30) else 0) for k in range(31)], 24, 0.2)
# knapped blade: coarse jittered facets, sharp scalloped edges
NL,NW=13,6
def half(u): return 0.027*(1-u**2.4)*(0.75+0.25*min(1,u*3))
bm=bmesh.new(); top={}; bot={}
for i in range(NL+1):
    u=i/NL
    for j in range(NW+1):
        s=j/NW*2-1; inner=0<j<NW and 0<i<NL
        x=0.005+0.118*u+(random.uniform(-.004,.004) if inner else 0)
        w=half(u)*(1+(0.11*((-1)**i) if j in (0,NW) else 0))+0.0006
        y=s*w+(random.uniform(-.0025,.0025) if inner else 0)+0.004*u*u
        th=0.0085*(1-abs(s)**1.6)*(1-u**3)*(1+random.uniform(-.3,.3) if inner else 1)
        a=bm.verts.new((x,y,Z+th)); top[i,j]=a
        bot[i,j]=a if j in (0,NW) or i==NL else bm.verts.new((x,y,Z-th))
for i in range(NL):
    for j in range(NW):
        for g,flip in ((top,False),(bot,True)):
            q=[g[i,j],g[i+1,j],g[i+1,j+1],g[i,j+1]]
            for t in ((q[0],q[1],q[2]),(q[0],q[2],q[3])):
                t=t[::-1] if flip else t
                if len(set(t))==3 and not bm.faces.get(t): bm.faces.new(t)
for j in range(NW):
    if top[0,j]!=bot[0,j] or top[0,j+1]!=bot[0,j+1]:
        f=list(dict.fromkeys([top[0,j],top[0,j+1],bot[0,j+1],bot[0,j]]))
        if len(f)>2: bm.faces.new(f)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
obj("Flint_Blade", bm, False)
coil("Bind", V((0.008,0,Z)), V((1,0,0)), 0.0195, 0.032, 13, 0.0016)
coil("Pommel", V((-0.112,0,Z)), V((1,0,0)), 0.0195, 0.016, 7, 0.0016)
finish(HERE,"FlintKnife",0.075)
