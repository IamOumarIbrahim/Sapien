import sys, os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
from lib import *
V=Vector
def pole(name, a, b, r0, r1, wob=0.014):
    pts=[]
    for k in range(25):
        t=k/24
        pts.append(a.lerp(b,t)+V((noise.noise(V((a.x*3,t*4,a.y))), noise.noise(V((t*4,a.y*3,5))), noise.noise(V((t*4,7,a.x)))))*wob)
    tube(name, pts, [r0+(r1-r0)*k/24 for k in range(25)], 14, 0.13)
def lash(name, c, axis, rad=0.062):
    axis=axis.normalized(); u=axis.orthogonal().normalized(); v=axis.cross(u)
    pts=[c+axis*(-0.05+0.1*k/150)+(u*math.cos(k/150*2*math.pi*7)+v*math.sin(k/150*2*math.pi*7))*rad for k in range(151)]
    tube(name, pts, [0.008]*151, 7)
# two upright forked posts, crossbar, foot rail, rear braces
for i,x in enumerate((-0.95,0.95)):
    pole(f"Pole_Post{i}", V((x,0,-0.1)), V((x,0,1.85)), 0.055, 0.038)
    pole(f"Pole_Brace{i}", V((x*1.04,0.75,-0.06)), V((x,0.06,1.42)), 0.038, 0.028)
pole("Pole_Top", V((-1.2,-0.07,1.66)), V((1.2,-0.07,1.66)), 0.042, 0.034)
pole("Pole_Foot", V((-1.15,-0.07,0.28)), V((1.15,-0.07,0.28)), 0.04, 0.033)
for i,x in enumerate((-0.95,0.95)):
    for z in (1.66,0.28): lash(f"Rope_Lash{i}_{int(z*10)}", V((x,-0.035,z)), V((1,0,1)), 0.078)
    lash(f"Rope_Brace{i}", V((x,0.04,1.42)), V((0,0.5,-1)), 0.064)
# stretched pelt: irregular outline with neck and four leg tabs
CX, CZ = 0.0, 0.97
def outline(a):
    lobes=sum(math.exp(-((math.atan2(math.sin(a-q),math.cos(a-q)))/0.17)**2) for q in (0.70,2.44,3.84,5.58))
    neck=math.exp(-((a-math.pi/2)/0.2)**2)
    c,s=math.cos(a),math.sin(a)
    base=1.0/((abs(c)/0.62)**3.5+(abs(s)/0.47)**3.5)**(1/3.5)
    return base*(0.9+0.42*lobes+0.24*neck+0.09*noise.noise(V((c*4,s*4,2)))+0.022*noise.noise(V((c*13,s*13,8))))
def skin(a,q,lift=0.0):
    r=outline(a)*q
    x,z=CX+r*math.cos(a), CZ+r*math.sin(a)
    y=-0.07+0.035*(1-q*q)+0.014*noise.noise(V((x*5,z*5,1)))+0.006*noise.noise(V((x*17,z*17,4)))
    y+=0.012*q**3*math.sin(a*14)+0.006*math.exp(-(x/0.03)**2)
    return V((x,y-lift,z))
NA,NR=180,30
bm=bmesh.new(); c=bm.verts.new(skin(0,0)); rings=[[bm.verts.new(skin(2*math.pi*i/NA,j/NR)) for i in range(NA)] for j in range(1,NR+1)]
for i in range(NA): bm.faces.new((c,rings[0][i],rings[0][(i+1)%NA]))
for a,b in zip(rings,rings[1:]):
    for i in range(NA): bm.faces.new((a[i],b[i],b[(i+1)%NA],a[(i+1)%NA]))
o=obj("Hide_Pelt",bm); m=o.modifiers.new("t",'SOLIDIFY'); m.thickness=0.009; m.offset=0
# thongs: pierce the hide near its edge and wrap the nearest frame member
for n,deg in enumerate((40,62,90,118,140,165,195,220,242,270,298,320,345,15)):
    a=math.radians(deg); p=skin(a,0.93)
    if 30<deg<150: t=V((p.x*1.2,-0.07,1.66)); axis=V((1,0,0))
    elif 210<deg<330: t=V((p.x*1.2,-0.07,0.28)); axis=V((1,0,0))
    else: t=V((math.copysign(0.95,p.x),0,p.z+(p.z-CZ)*0.25)); axis=V((0,0,1))
    R=0.05 if axis.x else 0.056
    d=(p-t); d-=axis*d.dot(axis); d.normalize(); u=axis.cross(d)
    edge=t+d*R
    tube(f"Rope_Thong{n}",[p+V((0,-0.012,0)), p.lerp(edge,0.5)+V((0,-0.008,0)), edge],[0.0065]*3,7)
    tube(f"Rope_Wrap{n}",[t+(d*math.cos(k/24*2*math.pi)+u*math.sin(k/24*2*math.pi))*R+axis*(0.012*k/24) for k in range(27)],[0.0065]*27,7)
    tube(f"Rope_Knot{n}",[p+V((-0.014,-0.011,0)),p+V((0,-0.02,0)),p+V((0.014,-0.011,0))],[0.008,0.012,0.008],8)
finish(HERE,"DryingRack",0.62)
