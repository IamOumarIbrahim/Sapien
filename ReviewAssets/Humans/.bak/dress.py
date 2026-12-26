# Dress a rigged body: fitted base layer + one top + one bottom, clay or baked PBR.
# blender -b --python dress.py -- <Man_T1> <top 0-8> <bottom 0-8> <skin 0-3> <name> clay|final
import bpy, bmesh, sys, os, math, random
import numpy as np
from mathutils import Vector as V, noise, geometry
from mathutils.bvhtree import BVHTree

HERE=os.path.dirname(os.path.abspath(__file__))
TAG,TOP,BOT,TONE,NAME,MODE=sys.argv[sys.argv.index("--")+1:]; TOP,BOT,TONE=int(TOP),int(BOT),int(TONE)
MAN=TAG.startswith("Man"); random.seed(hash((TOP,BOT))&0xffff); FINAL=MODE=="final"
OUT=os.path.join(HERE,"Attire" if not FINAL else "Tribes",NAME); os.makedirs(OUT,exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=f"{HERE}/Clay/{TAG}/{TAG}_rigged_clay.blend")
sc=bpy.context.scene
body=bpy.data.objects[f"SM_{TAG}_Body"]; hair=bpy.data.objects[f"SK_{TAG}_Hair"]; rig=bpy.data.objects[f"SKEL_{TAG}"]
for o in list(sc.objects):
    if o not in (body,hair,rig): bpy.data.objects.remove(o)
for pb in rig.pose.bones: pb.matrix_basis.identity()
rig.location=(0,0,0); body.hide_render=hair.hide_render=False
J={b.name:b.head_local.copy() for b in rig.data.bones}
VG=[g.name for g in body.vertex_groups]

# ---- dense body (subsurf 1) keeps weights and UVs ----
for m in list(body.modifiers): body.modifiers.remove(m)
bm=bmesh.new(); bm.from_mesh(body.data)
bmesh.ops.subdivide_edges(bm,edges=bm.edges[:],cuts=1,use_grid_fill=True,smooth=.6)
bm.to_mesh(body.data); bm.free()
me=body.data
co=[v.co.copy() for v in me.vertices]
W=[{VG[g.group]:g.weight for g in v.groups} for v in me.vertices]
def wsum(i,pre): return sum(w for n,w in W[i].items() if n.startswith(pre))
ARM=[wsum(i,("upperarm","lowerarm","hand","thumb","index","middle","ring","pinky")) for i in range(len(co))]
FORE=[wsum(i,("lowerarm","hand","thumb","index","middle","ring","pinky")) for i in range(len(co))]
HEAD=[wsum(i,("head","neck")) for i in range(len(co))]
polys=[list(p.vertices) for p in me.polygons]
# non-explicit body: flatten surface detail at the chest tips and groin before anything is built on it
def flatten():
    nb=[[] for _ in co]
    for e in me.edges: a,b=e.vertices; nb[a].append(b); nb[b].append(a)
    zc=J["spine_03"].z
    centres=[]
    for s_ in (1,-1):
        c=[p for i,p in enumerate(co) if p.x*s_>.04 and p.x*s_<.16 and ARM[i]<.3 and abs(p.z-zc)<.14]
        centres.append((min(c,key=lambda p:p.y),.038))
    hz=J["thigh_l"].z-.05
    c=[p for i,p in enumerate(co) if abs(p.x)<.015 and abs(p.z-hz)<.05]
    centres.append((min(c,key=lambda p:p.y),.085))
    pick=[i for i,p in enumerate(co) if ARM[i]<.3 and any((p-q).length<r for q,r in centres)]
    for _ in range(60):
        new=[sum((co[j] for j in nb[i]),V())/len(nb[i]) for i in pick]
        for i,p in zip(pick,new): co[i]=p
    for i in pick: me.vertices[i].co=co[i]
    me.update()
flatten()
full=BVHTree.FromPolygons(co,polys)
torso_p=[p for p in polys if not any(ARM[i]>.35 for i in p)]
torso=BVHTree.FromPolygons(co,torso_p)

waist=J["thigh_l"].z+(.085 if MAN else .095); knee=J["calf_l"].z; hipj=J["thigh_l"].z
neck=J["neck_01"].z; sh=J["upperarm_l"].z; ankle=J["foot_l"].z; cy=J["pelvis"].y
crotch=hipj-.075
front=[c for c in (co[i] for i in range(len(co)) if ARM[i]<.3) if abs(abs(c.x)-.085)<.03 and J["spine_02"].z<c.z<neck-.08]
bust=min(front,key=lambda c:c.y).z if not MAN else J["spine_03"].z+.03

# ---- materials (tiled CC0 source, baked later) ----
def mat(name,tex=None,tint=(1,1,1),rough=.8,scale=4.0,bump=.0015):
    if name in bpy.data.materials: return bpy.data.materials[name]
    m=bpy.data.materials.new(name); m.use_nodes=True; n,l=m.node_tree.nodes,m.node_tree.links; b=n["Principled BSDF"]
    b.inputs["Roughness"].default_value=rough
    if not FINAL: b.inputs["Base Color"].default_value=(.32,.28,.24,1); return m
    tc=n.new("ShaderNodeTexCoord"); no=n.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value=14; no.inputs["Detail"].default_value=8
    l.new(tc.outputs["Object"],no.inputs["Vector"])
    mr=n.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value=.3; mr.inputs["From Max"].default_value=.7
    mr.inputs["To Min"].default_value=.6; mr.inputs["To Max"].default_value=1.2; l.new(no.outputs["Fac"],mr.inputs["Value"])
    mix=n.new("ShaderNodeVectorMath"); mix.operation='SCALE'; l.new(mr.outputs[0],mix.inputs["Scale"])
    bp=n.new("ShaderNodeBump"); bp.inputs["Distance"].default_value=bump
    if tex:
        mp=n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value=(scale,)*3; l.new(tc.outputs["Object"],mp.inputs["Vector"])
        t=n.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(f"{HERE}/textures_cc0/{tex}.jpg",check_existing=True)
        t.projection='BOX'; t.projection_blend=.3; l.new(mp.outputs[0],t.inputs["Vector"])
        ml=n.new("ShaderNodeVectorMath"); ml.operation='MULTIPLY'; l.new(t.outputs["Color"],ml.inputs[0]); ml.inputs[1].default_value=tint
        l.new(ml.outputs[0],mix.inputs[0]); l.new(t.outputs["Color"],bp.inputs["Height"])
    else:
        mix.inputs[0].default_value=tint; l.new(no.outputs["Fac"],bp.inputs["Height"])
    l.new(mix.outputs[0],b.inputs["Base Color"]); l.new(bp.outputs[0],b.inputs["Normal"]); return m
LEATHER=lambda: mat("leather","brown_leather",(1,.9,.8),.62)
DARKL=lambda: mat("darkleather","fabric_leather_02",(.55,.4,.3),.55)
HIDE=lambda: mat("hide","brown_leather",(1.5,1.25,.95),.78,3)
LINEN=lambda: mat("linen","linen_gray",(1.15,.98,.7),.9,5)
WOOL=lambda: mat("wool","felt_gray",(.78,.66,.48),.95,4,.003)
FLEECE=lambda: mat("fleece","felt_gray",(.3,.2,.12),.95,5,.003)
FUR=lambda: mat("fur",None,(.16,.095,.05),.85,bump=.001)
FURL=lambda: mat("furlight",None,(.45,.36,.25),.85,bump=.001)
LEAF=lambda: mat("leaf",None,(.085,.16,.035),.6,bump=.001)
GRASS=lambda: mat("grass",None,(.42,.31,.11),.8,bump=.001)
BONE=lambda: mat("bone",None,(.6,.52,.36),.45,bump=.0006)
CORD=lambda: mat("cord",None,(.14,.09,.05),.9,bump=.001)

PARTS=[]
def add(name,verts,faces,m,weights):
    d=bpy.data.meshes.new(name); d.from_pydata(verts,[],faces); d.update()
    for p in d.polygons: p.use_smooth=True
    d.materials.append(m); o=bpy.data.objects.new(name,d); sc.collection.objects.link(o)
    for i,w in enumerate(weights):
        for n,x in w.items(): (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add([i],x,'REPLACE')
    PARTS.append(o); return o
def norm4(w):
    t=sorted(w.items(),key=lambda k:-k[1])[:4]; s=sum(x for _,x in t) or 1
    return {n:x/s for n,x in t}
tfi=[p for p in torso_p]
def near_w(p):
    loc,_,fi,_=full.find_nearest(p); acc={}
    for i in polys[fi]:
        k=1/((co[i]-loc).length+1e-4)
        for n,w in W[i].items(): acc[n]=acc.get(n,0)+w*k
    return norm4(acc)
def smoothstep(t): t=max(0,min(1,t)); return t*t*(3-2*t)
lx=1 if J["thigh_l"].x>0 else -1
def skirt_w(p):
    t=smoothstep((waist-.02-p.z)/((waist-knee)*.36)); side=smoothstep(.5+lx*p.x/.09)
    m=.72+.25*smoothstep(.5-(p.y-cy)/.16)
    return norm4({k:v for k,v in (("pelvis",1-m*t),("thigh_l",m*t*side),("thigh_r",m*t*(1-side))) if v>.001})

def cord(name,pts,r,m,wf,closed=False):
    verts=[]; faces=[]; S=8; n=len(pts)
    for i,p in enumerate(pts):
        d=(pts[(i+1)%n if closed else min(i+1,n-1)]-pts[i-1 if (closed or i) else 0]).normalized()
        a=d.orthogonal().normalized() if i==0 else (a-d*a.dot(d)).normalized(); b=d.cross(a)
        verts+=[p+(a*math.cos(k/S*6.283)+b*math.sin(k/S*6.283))*r for k in range(S)]
    for i in range(n if closed else n-1):
        j=(i+1)%n
        faces+=[(i*S+k,j*S+k,j*S+(k+1)%S,i*S+(k+1)%S) for k in range(S)]
    add(name,verts,faces,m,[wf(v) for v in verts])
N=120
def ring(z,pad):
    pts=[]
    for dz in (-.01,0,.01):
        for i in range(N):
            a=2*math.pi*i/N; d=V((math.cos(a),math.sin(a),0))
            h=torso.ray_cast(V((0,cy,z+dz))+d*.6,-d,.6)
            if h[0]: pts.append((h[0].x,h[0].y-cy))
    hull=[V(pts[i]) for i in geometry.convex_hull_2d(pts)]; out=[]
    for i in range(N):
        a=2*math.pi*i/N; d=V((math.cos(a),math.sin(a))); best=0
        for p,q in zip(hull,hull[1:]+hull[:1]):
            x=geometry.intersect_line_line_2d((0,0),d*2,p,q)
            if x: best=max(best,x.length)
        out.append(best or (out[-1] if out else .15))
    return [r+pad for r in out]
# ---- fitted shell copied from the body surface ----
def shell(name,pred,m,off,lo=-9,hi=9,smooth=8,thick=.004):
    sel=[p for p in polys if pred(p) and any(lo<co[i].z<hi for i in p)]
    ids=sorted({i for p in sel for i in p}); rm={i:k for k,i in enumerate(ids)}
    pts=[V((co[i].x,co[i].y,min(hi,max(lo,co[i].z)))) for i in ids]
    faces=[[rm[i] for i in p] for p in sel]
    nb=[set() for _ in pts]; ec={}
    for f in faces:
        for a,b in zip(f,f[1:]+f[:1]):
            nb[a].add(b); nb[b].add(a); e=(min(a,b),max(a,b)); ec[e]=ec.get(e,0)+1
    rim={}
    for (a_,b_),c in ec.items():
        if c==1: rim.setdefault(a_,[]).append(b_); rim.setdefault(b_,[]).append(a_)
    for _ in range(14):                 # even out stair-stepped cut edges
        pts=[p.lerp(sum((pts[j] for j in rim[k]),V())/len(rim[k]),.6) if k in rim else p for k,p in enumerate(pts)]
    def push():                         # never closer than `off` to the skin
        for k,p in enumerate(pts):
            loc,nor,_,_=full.find_nearest(p); d=(p-loc).dot(nor)
            if d<off: pts[k]=p+nor*(off-d)
    for _ in range(max(2,smooth//2)):   # relax then push out: cloth stretches taut over hollows and detail
        for _i in range(5):
            pts=[p if k in rim or not nb[k] else p.lerp(sum((pts[j] for j in nb[k]),V())/len(nb[k]),.6) for k,p in enumerate(pts)]
        push()
    cache={}
    def drape(p):                       # bridge chest and hips with a smooth cross-section
        for z0,z1 in ((bust-.11,bust+.09),(crotch+.015,waist)):
            if MAN and z0>crotch+.1: continue
            if z0<p.z<z1 and abs(p.x)<.19:
                k=round(p.z/.008)
                if k not in cache: cache[k]=ring(k*.008,off*.8)
                d=V((p.x,p.y-cy)); r=d.length
                i=int((math.atan2(d.y,d.x)%6.283)/6.283*N)%N
                t=min(1,(p.z-z0)/.025,(z1-p.z)/.025)
                if r>1e-5 and cache[k][i]>r:
                    d*=1+(cache[k][i]/r-1)*t; return V((d.x,cy+d.y,p.z))
        return p
    pts=[drape(p) for p in pts]
    for k,p in enumerate(pts):          # soft folds, outward only
        n_=full.find_nearest(p)[1]
        pts[k]=p+n_*(.0045*max(0,noise.noise(V((p.x*22,p.y*22,p.z*55)))) if not name.startswith("base") else 0)
        pts[k].z=max(pts[k].z,.006)
    if not name.startswith("base"):     # rolled, stitched hem on every open edge
        left=set(rim)
        while left:
            loop=[left.pop()]
            while True:
                nx=[j for j in rim[loop[-1]] if j in left]
                if not nx: break
                loop.append(nx[0]); left.discard(nx[0])
            if len(loop)>8:
                cord("hem",[pts[k]+full.find_nearest(pts[k])[1]*thick for k in loop],.0038,CORD(),near_w,loop[0] in rim[loop[-1]])
    o=add(name,pts,faces,m,[norm4(W[i]) for i in ids])
    so=o.modifiers.new("solid",'SOLIDIFY'); so.thickness=thick; so.offset=1; so.use_even_offset=False
    o["n"]=len(pts); return o

def on_torso(p): return all(ARM[i]<.45 for i in p)
def band(lo,hi,extra=lambda p:True): return lambda p: on_torso(p) and extra(p)
def upper(arm_to=0.0,neck_drop=.05,straps=False):
    """torso garment; arm_to 0 sleeveless, 1 short sleeve, 2 long sleeve"""
    def f(p):
        if any(HEAD[i]>.55 for i in p): return False
        a=max(ARM[i] for i in p)
        if arm_to==0: ok=a<.4
        elif arm_to==1: ok=all(FORE[i]<.1 and abs(co[i].x)<abs(J["upperarm_l"].x)+.1 for i in p)
        else: ok=all(wsum(i,("hand","thumb","index","middle","ring","pinky"))<.3 for i in p)
        c=co[p[0]]
        if c.y<cy and c.z>sh-neck_drop-.9*max(0,.07-abs(c.x)): ok=ok and abs(c.x)>.055
        return ok
    return f
def legs(p): return all(ARM[i]<.3 and wsum(i,("foot","ball"))<.3 for i in p)

# ---- wrapped skirt built from convex torso/leg cross-sections ----
def skirt(name,m,top,bot,pad=.016,flare=.02,jag=.03,fold=.012,rows=24,wf=skirt_w):
    verts=[]; prev=[0]*N; R=[]
    for j in range(rows+1):
        t=j/rows; z=top+(bot-top)*t
        r=[max(a,b) for a,b in zip(ring(z,pad),prev)]; prev=r; rr=[]
        for i in range(N):
            a=2*math.pi*i/N
            rad=r[i]+flare*t+fold*min(1,t*3)*(.5+.5*math.sin(a*13+2*noise.noise(V((a*2,t*2,BOT)))))**2
            zz=z+(noise.noise(V((math.cos(a)*9,math.sin(a)*9,TOP+.3)))*jag)*t**3
            verts.append(V((math.cos(a)*rad,cy+math.sin(a)*rad,zz))); rr.append(rad)
        R.append(rr)
    faces=[(j*N+i,(j+1)*N+i,(j+1)*N+(i+1)%N,j*N+(i+1)%N) for j in range(rows) for i in range(N)]
    o=add(name,verts,faces,m,[wf(v) for v in verts])
    so=o.modifiers.new("solid",'SOLIDIFY'); so.thickness=.005; so.offset=1
    o["n"]=len(verts); return o

# ---- details: every one is rooted on its parent surface ----
def samples(o,count,keep=lambda p:True):
    d=o.data; tris=[]
    for p in d.polygons:
        vs=[d.vertices[i].co for i in p.vertices]
        for k in range(1,len(vs)-1):
            t=(vs[0],vs[k],vs[k+1])
            if keep((t[0]+t[1]+t[2])/3): tris.append((t,p.normal.copy()))
    if not tris: return []
    ar=[geometry.area_tri(*t) for t,_ in tris]; out=[]
    for (a,b,c),n in random.choices(tris,ar,k=count):
        u,v=random.random(),random.random()
        if u+v>1: u,v=1-u,1-v
        p=a+(b-a)*u+(c-a)*v
        out_n=p-full.find_nearest(p)[0]
        if n.dot(out_n)<0: n=-n
        out.append((p,n))
    return out
def cards(o,kind,m,count,length,width,wf=None,lift=.25,keep=lambda p:True):
    verts=[]; faces=[]; wts=[]
    shape={"leaf":((0,0),(.25,.8),(.6,1),(1,0),(.6,-1),(.25,-.8)),"tuft":((0,.5),(1,0),(0,-.5)),"blade":((0,.5),(.6,.4),(1,0),(.6,-.4),(0,-.5))}[kind]
    for p,n in samples(o,count,keep):
        down=V((random.uniform(-.35,.35),random.uniform(-.35,.35),-1))
        t=(down-n*down.dot(n))
        if t.length<.05: t=n.orthogonal()
        t.normalize(); s=n.cross(t); L=length*random.uniform(.7,1.25); w=width*random.uniform(.7,1.2)
        base=p+n*.006; k=len(verts)
        for u,v in shape:
            q=base+t*(u*L)+s*(v*w/2)+n*(u*L*lift+.004*abs(v))
            loc,nor,_,_=full.find_nearest(q); d=(q-loc).dot(nor)
            if d<.008: q+=nor*(.008-d)
            verts.append(q); wts.append((wf or near_w)(q))
        faces.append(list(range(k,k+len(shape))))
    if verts: add(o.name+"_"+kind,verts,faces,m,wts)
def belt(z,pad=.022,r=.007,m=None,wf=None):
    R=ring(z,pad)
    cord("belt",[V((math.cos(i/N*6.283)*R[i],cy+math.sin(i/N*6.283)*R[i],z+.002*math.sin(i*1.9))) for i in range(N)],r,m or CORD(),wf or near_w,True)
def plates(rows,cols,z0,z1,angles,off,m,wf,taper=.9):
    """overlapping curved bone / hide lames laid on the torso cross-section"""
    h=(z0-z1)/rows
    for j in range(rows):
        for a0,a1 in angles:
            for c in range(cols):
                verts=[]; A=a0+(a1-a0)*(c+.06)/cols; B=a0+(a1-a0)*(c+.94)/cols
                for v in range(4):
                    z=z0-h*j-h*1.12*v/3; R=ring(z,off+.004*v/3)
                    for u in range(6):
                        a=A+(B-A)*u/5; i=int(a/6.283*N)%N
                        rr=R[i]; zz=z-(h*.18*(1-taper*math.sin(math.pi*u/5)) if v==3 else 0)
                        verts.append(V((math.cos(a)*rr,cy+math.sin(a)*rr,zz)))
                faces=[(v*6+u,(v+1)*6+u,(v+1)*6+u+1,v*6+u+1) for v in range(3) for u in range(5)]
                o=add("plate",verts,faces,m,[wf(p) for p in verts])
                so=o.modifiers.new("s",'SOLIDIFY'); so.thickness=.006; so.offset=1

def thin_hair():
    """game weight: drop whole strands (not the braid or ties), fatten the rest, then decimate gently"""
    bm=bmesh.new(); bm.from_mesh(hair.data); bm.normal_update(); seen=set(); drop=[]; k=0
    for v in bm.verts:
        if v in seen: continue
        isl=[v]; seen.add(v); i=0
        while i<len(isl):
            for e in isl[i].link_edges:
                o=e.other_vert(isl[i])
                if o not in seen: seen.add(o); isl.append(o)
            i+=1
        if len(isl)<200:
            k+=1
            if k%2: drop+=isl
            else:
                for q in isl: q.co+=q.normal*.0005
    bmesh.ops.delete(bm,geom=drop,context='VERTS'); bm.to_mesh(hair.data); bm.free()
    bpy.context.view_layer.objects.active=hair
    dm=hair.modifiers.new('dec','DECIMATE'); dm.ratio=.4
    while hair.modifiers[0]!=dm: hair.modifiers.move(len(hair.modifiers)-1,0)
    bpy.ops.object.modifier_apply(modifier=dm.name)
    print("HAIR tris",sum(len(p.vertices)-2 for p in hair.data.polygons))
thin_hair()

# ---- base layer: always worn, opaque, smoothed; skin beneath is removed ----
BASE=LEATHER()
base_lo,base_hi=crotch-.02,waist-.03
def briefs(p): return all(ARM[i]<.3 for i in p)
shell("base_briefs",briefs,BASE,.008,base_lo,base_hi,30)
covered=[(briefs,base_lo+.025,base_hi-.02)]
if not MAN:
    shell("base_band",upper(0,.12),BASE,.008,bust-.085,bust+.065,30)
    covered.append((upper(0,.12),bust-.06,bust+.04))

# ---- 9 tops ----
TOPS=["hide wrap","leather vest","leather tunic","linen wrap","wool tunic","fur mantle","leaf wrap","bone armour","war harness"]
BOTTOMS=["hide skirt","loincloth","leather leggings","leather shorts","wool wrap skirt","fur kilt","leaf skirt","grass skirt","armoured tassets"]
lowz=waist-.05
ch_lo=(bust-.1) if not MAN else J["spine_02"].z
def mantle(m,fm,off=.026):
    o=shell("mantle",lambda p: all(HEAD[i]<.6 and FORE[i]<.1 and abs(co[i].x)<abs(J["upperarm_l"].x)+.09 for i in p),m,off,sh-.15,neck-.005,14,.008)
    cards(o,"tuft",fm,2600,.055,.009)
def laces(z0,z1,m):
    for k in range(5):
        z=z0+(z1-z0)*k/5
        for s in (1,-1):
            pts=[]
            for t in range(7):
                u=t/6; x=s*(-.03+.06*u); zz=z+(z1-z0)/5*u
                h=full.ray_cast(V((x,-1,zz)),V((0,1,0)))[0]
                if h: pts.append(h+V((0,-.022,0)))
            if len(pts)>2: cord("lace",pts,.0028,m,near_w)
if TOP==0:
    shell("top",upper(0,-1),HIDE(),.014,ch_lo,bust+.085,14); belt(ch_lo+.012,.024,.005,wf=near_w)
elif TOP==1:
    shell("top",upper(0,.07),LEATHER(),.016,waist-.01,9,12,.006); laces(bust-.14,bust+.02,CORD()); belt(waist+.01,.028,.009,DARKL())
elif TOP==2:
    shell("top",upper(1,.03),DARKL(),.017,lowz-.06,9,14,.006); belt(waist,.03,.012,LEATHER()); laces(bust-.02,bust+.09,HIDE())
elif TOP==3:
    shell("top",upper(0,.035),LINEN(),.015,waist-.02,9,20,.004); belt(waist+.02,.028,.014,HIDE())
elif TOP==4:
    shell("top",upper(2,.02),WOOL(),.019,lowz-.09,9,18,.007); belt(waist,.033,.011)
elif TOP==5:
    shell("top",upper(0,.08),HIDE(),.014,waist+.02 if MAN else bust-.1,9,14); mantle(FUR(),FUR()); belt(waist+.035,.026)
elif TOP==6:
    o=shell("top",upper(0,-1),GRASS(),.013,bust-.11,bust+.08,18); cards(o,"leaf",LEAF(),700,.09,.05,lift=.12)
    belt(bust-.1,.027,.005)
elif TOP==7:
    shell("top",upper(0,.05),DARKL(),.015,waist-.01,9,14,.005)
    plates(3,7,bust+.075,waist+.04,[(3.55,5.87),(.5,2.64)],.034,BONE(),near_w)
    for z_ in (bust+.06,(bust+waist)/2+.04): belt(z_,.047,.004); belt(waist+.01,.05,.011,LEATHER())
else:
    shell("top",upper(0,.08),LEATHER(),.015,waist-.01,9,14,.005)
    plates(3,4,bust+.06,waist+.06,[(3.75,5.67),(.7,2.44)],.034,DARKL(),near_w)
    for s in (1,-1):
        o=shell("pauldron",lambda p,s=s: all(co[i].x*s>abs(J["upperarm_l"].x)-.055 and FORE[i]<.1 and HEAD[i]<.3 for i in p),DARKL(),.03,sh-.11,9,10,.009)
        cards(o,"tuft",FURL(),350,.05,.009)
    belt(waist+.02,.046,.012,DARKL())

# ---- 9 bottoms ----
mid=knee+(hipj-knee)*.45
if BOT==0: skirt("bot",HIDE(),waist,mid-.02,jag=.06); belt(waist-.01)
elif BOT==1:
    shell("bot",briefs,DARKL(),.014,crotch+.01,waist-.02,20)
    def flap(front_):
        verts=[]
        for j in range(20):
            z=waist-.015-(waist-mid)*j/19
            for u in range(9):
                x=(u/8-.5)*(.17-.04*j/19); R=ring(z,.026)
                a=math.acos(max(-1,min(1,x/max(R))))*(-1 if front_ else 1); i=int(a/6.283*N)%N
                verts.append(V((x,cy+math.sin(a)*R[i],z)))
        o=add("flap",verts,[(j*9+u,j*9+u+1,(j+1)*9+u+1,(j+1)*9+u) for j in range(19) for u in range(8)],HIDE(),[skirt_w(v) for v in verts])
        so=o.modifiers.new("s",'SOLIDIFY'); so.thickness=.005; so.offset=0
    flap(True); flap(False); belt(waist-.015,.028,.008)
elif BOT==2: shell("bot",legs,LEATHER(),.013,ankle+.03,waist,5); belt(waist-.01); belt_=None
elif BOT==3: shell("bot",legs,DARKL(),.014,knee+.07,waist,6); belt(waist-.01,.026,.009,HIDE())
elif BOT==4: skirt("bot",WOOL(),waist,knee-.09,pad=.02,flare=.035,jag=.012,fold=.02); belt(waist-.01,.03,.012,FLEECE())
elif BOT==5:
    o=skirt("bot",FUR(),waist,mid,jag=.03); cards(o,"tuft",FUR(),3200,.05,.009,skirt_w,.2); belt(waist-.01,.035,.011,LEATHER())
elif BOT==6:
    o=skirt("bot",GRASS(),waist,mid+.04); cards(o,"leaf",LEAF(),900,.12,.055,skirt_w,.1); belt(waist-.01)
elif BOT==7:
    o=skirt("bot",GRASS(),waist,crotch-.04,pad=.015,jag=.01); cards(o,"blade",GRASS(),1800,waist-mid-.06,.012,skirt_w,.06,lambda p:p.z>waist-.09)
    belt(waist-.01,.03,.012)
else:
    shell("bot",legs,DARKL(),.012,ankle+.03,waist,5)
    for row,(zt,zb,off) in enumerate(((waist,waist-.11,.026),(waist-.085,waist-.19,.033),(waist-.165,mid,.04))):
        plates(1,3,zt,zb,[(3.85,5.57),(.71,2.43),(-.62,.62),(2.52,3.76)],off,LEATHER() if row%2 else HIDE(),skirt_w)
    belt(waist-.005,.036,.012,DARKL())
# simple hide foot wraps for cold-weather looks
if TOP in (4,5,7,8) or BOT in (2,8):
    shell("shoe",lambda p: all(wsum(i,("calf","foot","ball"))>.6 for i in p),HIDE(),.012,-9,ankle+.09,14,.004)
    for s in (1,-1):
        f=J["foot_l" if s==lx else "foot_r"]
        for dz in (.03,.07):
            pts=[]
            for k in range(24):
                d=V((math.cos(k/24*6.283),math.sin(k/24*6.283),0)); o_=V((f.x,f.y,ankle+dz))
                h=full.ray_cast(o_+d*.11,-d,.11)[0]
                if h: pts.append(h+d*.02)
            if len(pts)>8: cord("tie",pts,.004,CORD(),near_w,True)

# ---- remove hidden skin under the base layer ----
dead={pi for pi,p in enumerate(polys) for pred,lo,hi in covered if pred(p) and all(lo<co[i].z<hi for i in p)}
bm=bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
bmesh.ops.delete(bm,geom=[bm.faces[i] for i in dead],context='FACES'); bm.to_mesh(me); bm.free()

# ---- apply modifiers, join attire, skin to rig ----
def sel(objs,active):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=active
for o in PARTS:
    sel([o],o)
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)
sel(PARTS,PARTS[0]); bpy.ops.object.join(); attire=PARTS[0]; attire.name=f"SK_{NAME}_Attire"
def skinned(o):
    o.parent=rig
    for m in list(o.modifiers):
        if m.type=='ARMATURE': o.modifiers.remove(m)
    o.modifiers.new("Armature",'ARMATURE').object=rig
skinned(attire); skinned(body); body.name=f"SK_{NAME}_Body"

# ---- render setup ----
sc.render.engine='CYCLES'
pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='OPTIX'; pr.get_devices()
for d in pr.devices: d.use=d.type=='OPTIX'
sc.cycles.device='GPU'

def bake_set(o,name,size):
    """bake the object's source materials into one D/R/N(DirectX) set and replace them"""
    img={k:bpy.data.images.new(f"T_{name}_{k}",size,size,alpha=False) for k in "DRN"}
    for k in "RN": img[k].colorspace_settings.name='Non-Color'
    nodes={}
    for m in o.data.materials:
        t=m.node_tree.nodes.new("ShaderNodeTexImage"); m.node_tree.nodes.active=t; nodes[m]=t
    sel([o],o); sc.cycles.samples=4
    for k,ty in (("D",'DIFFUSE'),("R",'ROUGHNESS'),("N",'NORMAL')):
        for m,t in nodes.items(): t.image=img[k]; m.node_tree.nodes.active=t
        kw=dict(type=ty,margin=6)
        if k=="D": kw["pass_filter"]={'COLOR'}
        bpy.ops.object.bake(**kw)
    px=np.empty(size*size*4,np.float32); img["N"].pixels.foreach_get(px); px[1::4]=1-px[1::4]
    d=os.path.join(OUT,"textures"); os.makedirs(d,exist_ok=True)
    for k in "DR":
        img[k].filepath_raw=f"{d}/T_{name}_{k}.png"; img[k].file_format='PNG'; img[k].save()
    dx=bpy.data.images.new("dx",size,size,alpha=False); dx.colorspace_settings.name='Non-Color'; dx.pixels.foreach_set(px)
    dx.filepath_raw=f"{d}/T_{name}_N.png"; dx.file_format='PNG'; dx.save()
    # preview material (flip green back for Blender)
    m=bpy.data.materials.new(f"M_{name}"); m.use_nodes=True; n,l=m.node_tree.nodes,m.node_tree.links; b=n["Principled BSDF"]
    def tex(im): t=n.new("ShaderNodeTexImage"); t.image=im; return t
    l.new(tex(img["D"]).outputs[0],b.inputs["Base Color"]); l.new(tex(img["R"]).outputs[0],b.inputs["Roughness"])
    nm=n.new("ShaderNodeNormalMap"); l.new(tex(img["N"]).outputs[0],nm.inputs["Color"]); l.new(nm.outputs[0],b.inputs["Normal"])
    o.data.materials.clear(); o.data.materials.append(m)
    for p in o.data.polygons: p.material_index=0

if FINAL:
    # skin: tone + mottling + warm extremities + lips, pores in the normal
    TONES=[(.56,.33,.21),(.40,.21,.12),(.23,.11,.06),(.11,.052,.03)]
    base=V(TONES[TONE]); EZ=max(c.z for c in co)-(.12 if MAN else .114); mz=EZ-.068
    col=me.color_attributes.new("tone",'FLOAT_COLOR','POINT')
    for i,v in enumerate(me.vertices):
        p=v.co; c=base.copy()
        hands=sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.startswith(("hand","foot","ball","index","middle")))
        c=c.lerp(V((c.x*1.05,c.y*.82,c.z*.8)),min(1,hands)*.5)
        lip=math.exp(-((p.x/.022)**4+((p.z-mz)/.0075)**2)) if p.y<J["head"].y-.055 else 0
        c=c.lerp(V((c.x*.85,c.y*.55,c.z*.6)),lip)
        col.data[i].color=(*c,1)
    skin=bpy.data.materials.new("skin"); skin.use_nodes=True; n,l=skin.node_tree.nodes,skin.node_tree.links; b=n["Principled BSDF"]
    at=n.new("ShaderNodeAttribute"); at.attribute_name="tone"; tc=n.new("ShaderNodeTexCoord")
    def nz(s):
        t=n.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value=s; t.inputs["Detail"].default_value=7
        l.new(tc.outputs["Object"],t.inputs["Vector"]); return t.outputs["Fac"]
    def mr(src,a,c,lo=.3,hi=.7):
        r=n.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value=lo; r.inputs["From Max"].default_value=hi
        r.inputs["To Min"].default_value=a; r.inputs["To Max"].default_value=c; l.new(src,r.inputs["Value"]); return r.outputs[0]
    s1=n.new("ShaderNodeVectorMath"); s1.operation='SCALE'; l.new(at.outputs["Color"],s1.inputs[0]); l.new(mr(nz(9),.82,1.14),s1.inputs["Scale"])
    s2=n.new("ShaderNodeVectorMath"); s2.operation='SCALE'; l.new(s1.outputs[0],s2.inputs[0]); l.new(mr(nz(160),.9,1.08),s2.inputs["Scale"])
    l.new(s2.outputs[0],b.inputs["Base Color"]); l.new(mr(nz(30),.42,.62),b.inputs["Roughness"])
    bp=n.new("ShaderNodeBump"); bp.inputs["Distance"].default_value=.0006; l.new(nz(550),bp.inputs["Height"]); l.new(bp.outputs[0],b.inputs["Normal"])
    # eyes get their own object and UVs
    head_i=body.vertex_groups["head"].index
    bm=bmesh.new(); bm.from_mesh(me); seen=set(); eyes=[]
    for v in bm.verts:
        if v in seen: continue
        isl=[v]; seen.add(v); k=0
        while k<len(isl):
            for e in isl[k].link_edges:
                o=e.other_vert(isl[k])
                if o not in seen: seen.add(o); isl.append(o)
            k+=1
        ctr=sum((q.co for q in isl),V())/len(isl)
        if len(isl)<3000 and abs(ctr.z-EZ)<.03 and max((q.co-ctr).length for q in isl)<.022: eyes.append(([q.index for q in isl],ctr))
    bm.free()
    me.materials.clear(); me.materials.append(skin)
    for p in me.polygons: p.material_index=0
    bake_set(body,NAME+"_Skin",2048)
    if eyes:
        eidx={i for ids,_ in eyes for i in ids}
        ec=me.color_attributes.new("eye",'FLOAT_COLOR','POINT')
        for ids,ctr in eyes:
            for i in ids:
                d=(me.vertices[i].co-ctr).normalized(); a=math.degrees(d.angle(V((0,-1,0))))
                c=(.01,.006,.004) if a<10 else (.09,.04,.015) if a<27 else (.45,.4,.36)
                ec.data[i].color=(*c,1)
        em=bpy.data.materials.new(f"M_{NAME}_Eye"); em.use_nodes=True; n,l=em.node_tree.nodes,em.node_tree.links
        at=n.new("ShaderNodeAttribute"); at.attribute_name="eye"; l.new(at.outputs["Color"],n["Principled BSDF"].inputs["Base Color"])
        n["Principled BSDF"].inputs["Roughness"].default_value=.08
        me.materials.append(em)
        for p in me.polygons:
            if all(i in eidx for i in p.vertices): p.material_index=1
    else: print("WARN no eyeball islands found")
    # attire: one unique, non-overlapping atlas
    sel([attire],attire)
    for u in list(attire.data.uv_layers): attire.data.uv_layers.remove(u)
    attire.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=.0015); bpy.ops.object.mode_set(mode='OBJECT')
    bake_set(attire,NAME+"_Attire",2048)
    hm=bpy.data.materials.new(f"M_{NAME}_Hair"); hm.use_nodes=True; b=hm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*((.09,.045,.02),(.045,.022,.01),(.012,.008,.006),(.006,.004,.004))[TONE],1)
    b.inputs["Roughness"].default_value=.45; hair.data.materials.clear(); hair.data.materials.append(hm)
    for p in hair.data.polygons: p.material_index=0
else:
    me.materials.clear(); me.materials.append(mat("skinclay",None))

# ---- renders ----
def obj(o): sc.collection.objects.link(o); return o
wd=bpy.data.worlds.new("w2"); sc.world=wd; wd.use_nodes=True; wd.node_tree.nodes["Background"].inputs[0].default_value=(.18,.19,.21,1)
d=bpy.data.meshes.new("floor"); d.from_pydata([(-5,-5,0),(5,-5,0),(5,5,0),(-5,5,0)],[],[(0,1,2,3)])
fl=obj(bpy.data.objects.new("floor",d))
fm=bpy.data.materials.new("f"); fm.use_nodes=True; fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.1,.09,.08,1); d.materials.append(fm)
for loc,e,sz in (((-1.8,-2.2,2.6),90,1.0),((2.4,-1.6,1.3),30,2.2),((1.3,2.2,2.4),90,.7)):
    l=bpy.data.lights.new("a",'AREA'); l.energy=e; l.size=sz; o=obj(bpy.data.objects.new("a",l)); o.location=loc
    o.rotation_euler=(V((0,0,1))-V(loc)).to_track_quat('-Z','Y').to_euler()
cam=bpy.data.cameras.new("c"); c=obj(bpy.data.objects.new("c",cam)); sc.camera=c
sc.cycles.samples=48; sc.cycles.use_denoising=True; sc.render.resolution_x,sc.render.resolution_y=600,1050
def shot(n,yaw,aim=None,dist=4.6,lens=85):
    aim=aim or V((0,0,.9)); a=math.radians(yaw); dv=V((math.sin(a),-math.cos(a),0))
    c.location=aim+dv*dist; c.rotation_euler=(-dv).to_track_quat('-Z','Y').to_euler(); cam.lens=lens
    sc.render.filepath=f"{OUT}/{n}.png"; bpy.ops.render.render(write_still=True)
shot("front",0); shot("side",90); shot("back",180)
if FINAL:
    shot("face",15,V((0,J["head"].y,J["head"].z+.07)),1.3,100)
    def turn(n,deg):
        pb=rig.pose.bones[n]; from mathutils import Matrix
        h=pb.head.copy(); pb.matrix=Matrix.Translation(h)@Matrix.Rotation(math.radians(deg),4,'X')@Matrix.Translation(-h)@pb.matrix; bpy.context.view_layer.update()
    turn("thigh_l",-35); turn("calf_l",25); turn("thigh_r",20); turn("calf_r",35); turn("upperarm_r",-25); turn("upperarm_l",20)
    shot("pose",55)
    for pb in rig.pose.bones: pb.matrix_basis.identity()
    bpy.context.view_layer.update()
    for o in (fl,c): pass
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{NAME}.blend",compress=True)
    sel([rig,body,attire,hair],rig)
    bpy.ops.export_scene.fbx(filepath=f"{OUT}/SK_{NAME}.fbx",use_selection=True,object_types={'ARMATURE','MESH'},
        add_leaf_bones=False,mesh_smooth_type='FACE',apply_unit_scale=True,bake_anim=False)
dg=bpy.context.evaluated_depsgraph_get(); tris=sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in (body,attire,hair))
lowest=min(v.co.z for o in (body,attire) for v in o.data.vertices)
loose=sum(1 for v in attire.data.vertices if full.find_nearest(v.co)[3]>.22)
print(f"DRESS {NAME} {TAG} top='{TOPS[TOP]}' bottom='{BOTTOMS[BOT]}' tris={tris} min_z_cm={lowest*100:.1f} far_verts={loose}")
