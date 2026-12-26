# Pleistocene Homo sapiens man + woman: skeleton, silhouette, clay. Review only, no UE import.
# blender -b --python build.py -- Man|Woman [quick]
import bpy, bmesh, sys, os, math, random
from mathutils import Vector as V, Matrix, noise, geometry
from mathutils.bvhtree import BVHTree
from bl_ext.blender_org.mpfb.services.humanservice import HumanService
from bl_ext.blender_org.mpfb.services.targetservice import TargetService
from bl_ext.blender_org.mpfb.services.locationservice import LocationService

HERE=os.path.dirname(os.path.abspath(__file__))
args=sys.argv[sys.argv.index("--")+1:]; WHO=args[0]; QUICK="quick" in args
MAN=WHO=="Man"; OUT=os.path.join(HERE,WHO); os.makedirs(OUT,exist_ok=True)
random.seed(7 if MAN else 11)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.preferences.addon_enable(module="bl_ext.blender_org.mpfb")
sc=bpy.context.scene

# ---------------- body ----------------
macro=TargetService.get_default_macro_info_dict()
macro.update(gender=1.0 if MAN else 0.0, age=0.5, muscle=0.80 if MAN else 0.68, weight=0.46 if MAN else 0.48,
             height=0.6 if MAN else 0.5, proportions=0.65, cupsize=0.45, firmness=0.6)
macro["race"]={"african":0.45,"caucasian":0.40,"asian":0.15}
h=HumanService.create_human(macro_detail_dict=macro, mask_helpers=False)
TD=LocationService.get_mpfb_data("targets")
def target(path,w):
    p=os.path.join(TD,path+".target.gz")
    if os.path.exists(p): TargetService.load_target(h,p,weight=w,name=path.replace("/","_"))
    else: print("MISSING TARGET",path)
def both(path,w):
    d,n=path.split("/")
    for s in "lr": target(f"{d}/{s}-{n}",w)
T_MAN={"torso/measure-shoulder-dist-incr":.35,"torso/torso-muscle-pectoral-incr":.4,"torso/torso-muscle-dorsi-incr":.5,
       "torso/measure-waist-circ-decr":.2,"neck/measure-neck-circ-incr":.3,"chin/chin-width-incr":.35,"chin/chin-prominent-incr":.2,
       "forehead/forehead-temple-decr":.2,"eyebrows/eyebrows-trans-forward":.45,"eyebrows/eyebrows-trans-down":.2}
T_WOMAN={"hip/hip-scale-horiz-incr":.2,"torso/measure-waist-circ-decr":.15,"torso/torso-muscle-dorsi-incr":.2,
         "eyebrows/eyebrows-trans-forward":.12,"chin/chin-width-incr":.1}
for k,w in (T_MAN if MAN else T_WOMAN).items(): target(k,w)
for n,w in (("upperarm-muscle-incr",.35),("lowerarm-muscle-incr",.45),("upperarm-shoulder-muscle-incr",.35)): both("arms/"+n,w if MAN else w*.45)
for n,w in (("upperleg-muscle-incr",.45),("lowerleg-muscle-incr",.5)): both("legs/"+n,w if MAN else w*.6)
TargetService.bake_targets(h)
rig=HumanService.add_builtin_rig(h,"game_engine")
bpy.context.view_layer.update()

gi={g.name:g.index for g in h.vertex_groups}
def inw(v,names,th=.5): return sum(g.weight for g in v.groups if g.group in names)>th
body_ids={gi["body"]}
eye_ids={gi[n] for n in ("helper-l-eye","helper-r-eye") if n in gi}
arm_ids={i for n,i in gi.items() if n.split("_")[0] in ("upperarm","lowerarm","hand","thumb","index","middle","ring","pinky")}
keep=[inw(v,body_ids) or inw(v,eye_ids) for v in h.data.vertices]
arm=[inw(v,arm_ids,.35) for v in h.data.vertices]
for md in list(h.modifiers): h.modifiers.remove(md)
bpy.context.view_layer.update()
mw=h.matrix_world.copy()
me=h.data.copy(); me.transform(mw)
VG=[g.name for g in h.vertex_groups]

# true scale: exact stature, soles on z=0
zs=[v.co.z for v,k in zip(me.vertices,keep) if k]
STATURE=1.75 if MAN else 1.63
s=STATURE/(max(zs)-min(zs))
X=Matrix.Scale(s,4)@Matrix.Translation((0,0,-min(zs)))
me.transform(X)
J={b.name:(X@rig.matrix_world@b.head.copy(), X@rig.matrix_world@b.tail.copy()) for b in rig.pose.bones}
rig.data.transform(X@rig.matrix_world); rig.matrix_world=Matrix()
rig.name=f"SKEL_{WHO}"; rig.parent=None

bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
armlayer=bm.verts.layers.int.new("arm")
for i,v in enumerate(bm.verts): v[armlayer]=arm[i]
bmesh.ops.delete(bm,geom=[v for v in bm.verts if not keep[v.index]],context='VERTS')
bm.to_mesh(me); bm.free()
body=bpy.data.objects.new(f"SM_{WHO}_Body",me); sc.collection.objects.link(body)
bpy.data.objects.remove(h)
for p in me.polygons: p.use_smooth=True
me.materials.clear()

def bvh_of(filter_arm):
    a=me.attributes["arm"].data
    polys=[list(p.vertices) for p in me.polygons if not (filter_arm and any(a[i].value for i in p.vertices))]
    return BVHTree.FromPolygons([v.co.copy() for v in me.vertices],polys)
torso=bvh_of(True); full=bvh_of(False)

# ---------------- materials ----------------
def clay(name,col,rough=.62,bump=.0005,scale=240):
    m=bpy.data.materials.new(name); m.use_nodes=True; n,l=m.node_tree.nodes,m.node_tree.links; b=n["Principled BSDF"]
    b.inputs["Base Color"].default_value=(*col,1); b.inputs["Roughness"].default_value=rough
    tc=n.new("ShaderNodeTexCoord"); t=n.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value=scale; t.inputs["Detail"].default_value=6
    l.new(tc.outputs["Object"],t.inputs["Vector"]); bp=n.new("ShaderNodeBump"); bp.inputs["Distance"].default_value=bump; bp.inputs["Strength"].default_value=.6
    l.new(t.outputs["Fac"],bp.inputs["Height"]); l.new(bp.outputs[0],b.inputs["Normal"]); return m
CLAY=clay("clay_body",(.36,.31,.27)); CLOTH=clay("clay_hide",(.27,.235,.205),.75,.0016,110)
HAIR=clay("clay_hair",(.23,.2,.175),.6,.0004,600); CORD=clay("clay_cord",(.22,.19,.165),.8,.0006,500)
me.materials.append(CLAY)
sub=body.modifiers.new("sub",'SUBSURF'); sub.levels=sub.render_levels=2
CLOTHES=[]; HAIRS=[]

def mesh_obj(name,verts,faces,mat,group,smooth=True):
    m=bpy.data.meshes.new(name); m.from_pydata(verts,[],faces); m.update()
    for p in m.polygons: p.use_smooth=smooth
    m.materials.append(mat); o=bpy.data.objects.new(name,m); sc.collection.objects.link(o); group.append(o); return o

def tube(name,paths,radii,mat,group,res=3):
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='3D'; cu.bevel_depth=1; cu.bevel_resolution=res; cu.use_fill_caps=True
    for pts,rr in zip(paths,radii):
        sp=cu.splines.new('POLY'); sp.points.add(len(pts)-1)
        for i,(p,r) in enumerate(zip(pts,rr)): sp.points[i].co=(*p,1); sp.points[i].radius=r
    cu.materials.append(mat); o=bpy.data.objects.new(name,cu); sc.collection.objects.link(o); group.append(o); return o

# ---------------- garments ----------------
N=180
def ring(z,cy,pad):
    """convex cross-section of the torso/legs at height z, as radii around (0,cy)"""
    pts=[]
    for dz in (-.008,0,.008):
        for i in range(N):
            a=2*math.pi*i/N; d=V((math.cos(a),math.sin(a),0))
            hit=torso.ray_cast(V((0,cy,z+dz))+d*.6,-d,.6)     # from outside inwards = outermost surface
            if hit[0]: pts.append((hit[0].x,hit[0].y-cy))
    hull=[V(pts[i]) for i in geometry.convex_hull_2d(pts)]
    out=[]
    for i in range(N):
        a=2*math.pi*i/N; d=V((math.cos(a),math.sin(a))); best=0
        for p,q in zip(hull,hull[1:]+hull[:1]):
            x=geometry.intersect_line_line_2d((0,0),d*2,p,q)
            if x: best=max(best,x.length)
        out.append(best)
    for i in range(N):
        if out[i]==0: out[i]=out[i-1]
    return [r+pad for r in out]

def shell(name,rings,cy,thick,mat=None):
    verts=[V((math.cos(2*math.pi*i/N)*r[i], cy+math.sin(2*math.pi*i/N)*r[i], z[i])) for z,r in rings for i in range(N)]
    faces=[(j*N+i,(j+1)*N+i,(j+1)*N+(i+1)%N,j*N+(i+1)%N) for j in range(len(rings)-1) for i in range(N)]
    o=mesh_obj(name,verts,faces,mat or CLOTH,CLOTHES)
    so=o.modifiers.new("solid",'SOLIDIFY'); so.thickness=thick; so.offset=1; so.use_even_offset=False
    bv=o.modifiers.new("bev",'BEVEL'); bv.width=thick*.35; bv.segments=2; bv.limit_method='ANGLE'
    ss=o.modifiers.new("sub",'SUBSURF'); ss.levels=ss.render_levels=1
    return o

def cord(name,z,radii,cy,r,off):
    pts=[]
    for i in range(N+1):
        a=2*math.pi*i/N; R=radii[i%N]+off
        pts.append((math.cos(a)*R,cy+math.sin(a)*R,z+.0015*math.sin(a*60)))
    tube(name,[pts],[[r]*len(pts)],CORD,CLOTHES)
    tw=[]
    for i in range(N*3+1):
        a=2*math.pi*i/(N*3); R=radii[(i//3)%N]+off+r*.55*math.cos(a*90)
        tw.append((math.cos(a)*R,cy+math.sin(a)*R,z+r*.85*math.sin(a*90)))
    tube(name+"_twist",[tw],[[r*.55]*len(tw)],CORD,CLOTHES,2)

pelvis=J["pelvis"][0]; cy=pelvis.y
knee=J["calf_l"][0].z; hipj=J["thigh_l"][0].z
waist=hipj+(.085 if MAN else .095)
hem=knee+(hipj-knee)*(.36 if MAN else .22)
def wrap(name,top,bot,pad,flare,phase,drop_front):
    n=34; rings=[]; prev=[0]*N
    for j in range(n+1):
        t=j/n; z0=top+(bot-top)*t
        r=ring(z0,cy,pad)
        r=[max(a,b) for a,b in zip(r,prev)]; prev=r
        rr=[]; zz=[]
        for i in range(N):
            a=2*math.pi*i/N
            fold=(.5+.5*math.sin(a*13+phase+2.2*noise.noise(V((a*1.7,t*2,phase)))))**2
            rr.append(r[i]+flare*t + (.004+.018*t)*fold*min(1,t*3) + .004*abs(noise.noise(V((a*9,z0*30,phase)))))
            jag=noise.noise(V((math.cos(a)*5,math.sin(a)*5,phase)))*.035+noise.noise(V((math.cos(a)*22,math.sin(a)*22,3)))*.014
            slant=drop_front*max(0,-math.sin(a))**6     # front apron flap
            zz.append(z0+(jag-slant)*t**3)
        rings.append((zz,rr))
    shell(name,rings,cy,.006); return rings
w=wrap("Wrap",waist,hem,.014,.012 if MAN else .02,1.3,.05 if MAN else 0)
# overlapping rolled fold at the waist + twisted sinew belt with hanging tails
top=ring(waist-.02,cy,.009)
shell("Waistfold",[([waist+.012-.05*k/6+.004*noise.noise(V((i*.07,k,0))) for i in range(N)],
                   [top[i]+.005+.006*math.sin(math.pi*k/6)+.003*abs(noise.noise(V((i*.13,k*.5,1)))) for i in range(N)]) for k in range(7)],cy,.006)
beltr=ring(waist-.012,cy,.009); cord("Belt",waist-.012,beltr,cy,.0055,.020)
fa=int(N*.75)-9; a=2*math.pi*fa/N
front=V((math.cos(a)*(beltr[fa]+.028),cy+math.sin(a)*(beltr[fa]+.028),waist-.012))
bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=3,radius=.013)
for v in bm.verts: v.co*=1+.25*noise.noise(v.co*140); v.co+=front
km=bpy.data.meshes.new("Knot"); bm.to_mesh(km); bm.free(); km.materials.append(CORD)
ko=bpy.data.objects.new("Knot",km); sc.collection.objects.link(ko); CLOTHES.append(ko)
for dx,ln in ((-.012,.17),(.014,.12)):
    pts=[front]
    for k in range(1,15):
        t=k/14; z=front.z-ln*t; x=front.x+dx*t*1.6
        hit=None
        for o_ in CLOTHES:
            if o_.name.startswith("Wrap"):
                tr=BVHTree.FromPolygons([v.co for v in o_.data.vertices],[p.vertices for p in o_.data.polygons])
                hit=tr.ray_cast(V((x,cy-.8,z)),V((0,1,0)))[0]
        pts.append(V((x,min(front.y,(hit.y if hit else front.y)-.017),z)))
    tube("Tail",[pts],[[.0042]*14+[.0065]],CORD,CLOTHES)

if not MAN:
    bz=J["spine_03"][0].z
    # find the fullest chest height, then build the binding around it
    cand=[(min((torso.ray_cast(V((x,-1,z)),V((0,1,0)))[0] or V((0,9,0))).y for x in (-.085,.085)),z)
          for z in [J["spine_02"][0].z+i*.005 for i in range(0,70)] if z<J["neck_01"][0].z-.08]
    bust=min(cand)[1]; hi=bust+.072; lo=bust-.082
    n=30; rings=[]
    for j in range(n+1):
        t=j/n; z0=hi+(lo-hi)*t; r=ring(z0,cy,.006)
        rings.append(([z0+.006*noise.noise(V((math.cos(2*math.pi*i/N)*4,math.sin(2*math.pi*i/N)*4,2)))*(1 if j in(0,n) else .3) for i in range(N)],
                      [r[i]+.0025*abs(noise.noise(V((i*.11,z0*55,5)))) for i in range(N)]))
    shell("ChestBind",rings,cy,.005)
    for zc in (hi-.008,lo+.008): cord("Lace",zc,ring(zc,cy,.006),cy,.0032,.009)

# ---------------- hair ----------------
eye=[me.vertices[i].co for i in range(len(me.vertices))]
hd=J["head"][0]; topz=max(v.co.z for v in me.vertices)
ep=[v.co for v in me.vertices if abs(v.co.x-.032)<.012 and v.co.z>topz-.17 and v.co.z<topz-.09 and v.co.y<hd.y-.02]
EZ=topz-(.118 if MAN else .112)
headv=[v.co for v in me.vertices if v.co.z>hd.z]
ymin=min(c.y for c in headv); ymax=max(c.y for c in headv); ym=(ymin+ymax)/2
def hairline(p):
    f=(p.y-ymin)/(ymax-ymin)           # 0 face, 1 back of head
    side=min(1,abs(p.x)/.07)
    if f<.28: return EZ+.062-.008*side
    if f<.5: return EZ+.035
    if f<.62: return EZ+.028 if abs(p.x)>.05 else EZ+.04
    return EZ-.055
def scalp(p): return p.z>hairline(p)+.006*noise.noise(p*90) and p.z>hd.z-.02
def on(p,off):
    loc,nor,_,_=full.find_nearest(p); return loc+nor*off
tie=full.ray_cast(V((0,1,EZ-.03)),V((0,-1,0)))[0]+V((0,.022,0))

def scatter(filter_,count):
    tris=[]
    for p in me.polygons:
        vs=[me.vertices[i].co for i in p.vertices]
        for k in range(1,len(vs)-1):
            tri=(vs[0],vs[k],vs[k+1])
            if any(filter_(v) for v in tri): tris.append(tri)
    areas=[geometry.area_tri(*t) for t in tris]; out=[]
    while len(out)<count:
        a,b,c=random.choices(tris,areas)[0]; u,v=random.random(),random.random()
        if u+v>1: u,v=1-u,1-v
        p=a+(b-a)*u+(c-a)*v
        if filter_(p): out.append(p)
    return out

# scalp clumps flow over the skull into the tie
paths=[];rad=[]
for root in scatter(scalp,2600):
    p=root.copy(); pts=[on(p,.001)]
    lift=random.uniform(.004,.011); ph=random.random()*9
    for k in range(1,26):
        d=tie-p
        if d.length<.02: break
        nor=full.find_nearest(p)[1]; t=d-nor*d.dot(nor)
        if t.length<.02: t=V((0,.3,1))-nor*nor.z
        step=t.normalized()*.012+V((noise.noise(p*45+V((ph,0,0))),0,noise.noise(p*45+V((0,ph,0)))))*.0035
        p=on(p+step,0); pts.append(on(p,lift*min(1,k/4)))
    pts.append(tie.lerp(pts[-1],.3))
    if len(pts)>2:
        r=random.uniform(.0009,.0018); paths.append(pts); rad.append([r*(.35 if i==0 else 1) for i in range(len(pts))])
tube("HairScalp",paths,rad,HAIR,HAIRS,1)

# braid down the back, kept off the body and clothing
length=.17 if MAN else .42
allc=torso
cen=[]; prevy=tie.y
for k in range(121):
    t=k/120; z=tie.z-length*t
    hit=torso.ray_cast(V((0,1,z)),V((0,-1,0)))[0]
    y=max(tie.y+.008*math.sin(t*3), (hit.y if hit else -9)+.03)
    y=prevy+max(-.004,y-prevy); prevy=y
    cen.append(V((0,y,z)))
for strand in range(3):
    for fil in range(14):
        pts=[];rr=[]
        fa_=random.random()*6.28; fr=random.random()**.5*.0095
        for k,c in enumerate(cen):
            t=k/120; ph=t*length*95+strand*2.094
            w_=(1-.45*t)*(1.25 if MAN else 1.3)
            q=c+V((math.sin(ph)*.0145*w_, math.sin(2*ph)*.0075*w_, 0))+V((math.cos(fa_),math.sin(fa_)*.6,0))*fr*w_
            pts.append(q); rr.append(.0028*(1-.5*t))
        paths_=pts
        tube(f"Braid{strand}_{fil}",[pts],[rr],HAIR,HAIRS,2)
for zk,rw in ((0,.028),(120,.013)):
    c=cen[zk]
    pts=[c+V((math.cos(a/40*6.283*4)*rw,math.sin(a/40*6.283*4)*rw*.75,-.022*a/160+.008)) for a in range(161)]
    tube("Tie",[pts],[[.0032]*161],CORD,HAIRS)
end=cen[-1]; paths=[];rad=[]
for i in range(70):
    d=V((random.uniform(-1,1),random.uniform(-.6,.6),0))*.012; L=random.uniform(.03,.065)
    paths.append([end+d*.4,end+d*.8+V((0,0,-L*.5)),end+d*1.5+V((0,.004,-L))]); rad.append([.0022,.0017,.0003])
tube("Tassel",paths,rad,HAIR,HAIRS,2)

# brows
def ray_front(x,z): return full.ray_cast(V((x,-1,z)),V((0,1,0)))
paths=[];rad=[]
for side in (-1,1):
    for i in range(170):
        u=random.random(); x=side*(.014+.042*u); z=EZ+.0185+.006*math.sin(u*2.6)+random.uniform(-.0028,.0028)
        a_=ray_front(x,z)[0]; b_=ray_front(x+side*.007,z+.0022-.004*u)[0]
        if a_ and b_ and (a_-b_).length<.02:
            paths.append([a_+V((0,-.0003,0)),(a_+b_)/2+V((0,-.0016,0)),b_+V((0,-.0006,0))]); rad.append([.0006,.00048,.00012])
tube("Brows",paths,rad,HAIR,HAIRS,1)

if MAN:   # short full beard and moustache
    mouth=EZ-.068
    def beard(p):
        f=(p.y-ymin)/(ymax-ymin)
        if not (hd.z-.09<p.z<EZ-.035) or f>.55: return False
        if abs(p.x)<.031 and mouth-.008<p.z<mouth+.008 and f<.25: return False   # lips
        if abs(p.x)<.028 and p.z>mouth+.019: return False                        # nose
        jawlow=EZ-.122+ .09*max(0,f-.2)
        cheek=mouth+.012+ .55*max(0,abs(p.x)-.03)+ .12*max(0,f-.3)
        return jawlow<p.z<cheek
    paths=[];rad=[]
    for r_ in scatter(beard,3200):
        n_=full.find_nearest(r_)[1]
        d=(V((r_.x*1.5,-.1,-1))+V((noise.noise(r_*80),noise.noise(r_*80+V((3,0,0))),0))*.7).normalized()
        t=(d-n_*d.dot(n_)).normalized()
        L=random.uniform(.008,.017)*(1.5 if r_.z<mouth-.025 else 1)
        a_=r_; b_=r_+t*L*.5+n_*L*.28; c_=r_+t*L+n_*L*.32
        paths.append([a_,b_,c_]); rad.append([.0012,.0009,.00015])
    tube("Beard",paths,rad,HAIR,HAIRS,1)

# ---------------- rig ----------------
DEFORM=set(rig.data.bones.keys())
for n in VG: body.vertex_groups.new(name=n)
# eyeballs follow the head
eyev=[v.index for v in me.vertices if any(g.group in eye_ids and g.weight>.5 for g in v.groups)]
for g in body.vertex_groups: g.remove(eyev)
body.vertex_groups["head"].add(eyev,1,'REPLACE')
for g in [g for g in body.vertex_groups if g.name not in DEFORM]: body.vertex_groups.remove(g)
def clean(v_w):
    top=sorted(v_w.items(),key=lambda k:-k[1])[:4]; t=sum(w for _,w in top) or 1
    return {n:w/t for n,w in top}
names=[g.name for g in body.vertex_groups]
BW=[clean({names[g.group]:g.weight for g in v.groups if g.weight>.001}) for v in me.vertices]
def assign(o,W):
    for v,w in zip(o.data.vertices,W):
        for n,x in w.items(): (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add([v.index],x,'REPLACE')
assign(body,BW)
unweighted=sum(1 for w in BW if not w)
ap=me.attributes["arm"].data
tpolys=[p for p in me.polygons if not any(ap[i].value for i in p.vertices)]
def from_body(co):
    loc,_,fi,_=torso.find_nearest(co); acc={}
    for i in tpolys[fi].vertices:
        k=1/((me.vertices[i].co-loc).length+1e-4)
        for n,w in BW[i].items(): acc[n]=acc.get(n,0)+w*k
    return clean(acc)
lx=1 if J["thigh_l"][0].x>0 else -1
def smooth(t): t=max(0,min(1,t)); return t*t*(3-2*t)
def skirt_w(co):
    t=smooth((waist-.02-co.z)/((waist-knee)*.36))
    side=smooth(.5+lx*co.x/.09)
    m=.72+.25*smooth(.5-(co.y-cy)/.16)     # front drapes with the thigh, back hangs more
    return clean({k:v for k,v in (("pelvis",1-m*t),("thigh_l",m*t*side),("thigh_r",m*t*(1-side))) if v>.001})
def to_mesh(o):
    dg=bpy.context.evaluated_depsgraph_get()
    m=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); m.transform(o.matrix_world)
    n=bpy.data.objects.new(o.name,m); sc.collection.objects.link(n); bpy.data.objects.remove(o); return n
def join(parts,name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active=parts[0]; bpy.ops.object.join()
    parts[0].name=name; return parts[0]
def skin(group,name,fn):
    parts=[]
    for o in list(group):
        key=o.name; o=to_mesh(o); assign(o,[fn(key,v.co) for v in o.data.vertices]); parts.append(o)
    group[:]=[join(parts,name)]
neckz=J["neck_01"][0].z
def cloth_w(key,co):
    if key.startswith(("Wrap","Tail")): return skirt_w(co)
    return from_body(co)
def hair_w(key,co):
    if key.startswith(("Braid","Tie","Tassel")) and co.z<neckz+.02: 
        k=smooth((neckz+.02-co.z)/.07); w=from_body(co); w={n:v*k for n,v in w.items()}; w["head"]=w.get("head",0)+1-k; return clean(w)
    return {"head":1.0}
skin(CLOTHES,f"SK_{WHO}_Wraps",cloth_w)
skin(HAIRS,f"SK_{WHO}_Hair",hair_w)
for o in [body]+CLOTHES+HAIRS:
    o.parent=rig
    md=o.modifiers.new("Armature",'ARMATURE'); md.object=rig
    while o.modifiers[0]!=md: o.modifiers.move(len(o.modifiers)-1,0)
# joint check: every deform joint must sit inside the skin
def inside(p):
    votes=0
    for d in (V((.577,.577,.577)),V((-.6,.64,-.48)),V((.36,-.8,.48))):
        n=0; o=p.copy()
        for _ in range(60):
            hit=full.ray_cast(o,d)
            if not hit[0]: break
            n+=1; o=hit[0]+d*1e-5
        votes+=n%2
    return votes>=2
outside=[n for n,(a,b) in J.items() if n.lower()!="root" and not inside(a)]
print(f"RIG {WHO} bones={len(rig.data.bones)} unweighted_verts={unweighted} joints_outside_skin={outside}")
def turn(n,axis,deg):
    pb=rig.pose.bones[n]; c=pb.head.copy()
    pb.matrix=Matrix.Translation(c)@Matrix.Rotation(math.radians(deg),4,axis)@Matrix.Translation(-c)@pb.matrix
    bpy.context.view_layer.update()
def pose(name):
    for pb in rig.pose.bones: pb.matrix_basis=Matrix()
    rig.location=(0,0,0); bpy.context.view_layer.update()
    sx={s:(1 if J["upperarm"+s][0].x>0 else -1) for s in ("_l","_r")}
    if name=="walk":
        turn("thigh_l",'X',-28); turn("calf_l",'X',10); turn("thigh_r",'X',18); turn("calf_r",'X',32); turn("foot_r",'X',-10)
        turn("upperarm_r",'X',-24); turn("upperarm_l",'X',20); turn("lowerarm_r",'X',-25); turn("lowerarm_l",'X',-10)
        turn("spine_02",'X',4)
    if name=="crouch":
        turn("spine_01",'X',18); turn("spine_02",'X',10); turn("head",'X',-18)
        for s in ("_l","_r"):
            turn("thigh"+s,'X',-70); turn("calf"+s,'X',96); turn("foot"+s,'X',-26)
            turn("upperarm"+s,'X',-35); turn("lowerarm"+s,'X',-45)
    if name=="reach":
        for s in ("_l","_r"):
            turn("clavicle"+s,'Y',-14*sx[s]); turn("upperarm"+s,'Y',-95*sx[s]); turn("lowerarm"+s,'X',-35)
    bpy.context.view_layer.update()
    if name!="rest":
        ev=body.evaluated_get(bpy.context.evaluated_depsgraph_get()); m=ev.to_mesh()
        rig.location.z=-min(v.co.z for v in m.vertices); ev.to_mesh_clear()
        bpy.context.view_layer.update()

# ---------------- skeleton ----------------
BONE=clay("bone",(.62,.56,.44),.55,.0004,300)
SKEL=[]
def ball(c,r,sc_=(1,1,1),mat=BONE):
    bm=bmesh.new(); bmesh.ops.create_icosphere(bm,subdivisions=3,radius=r)
    for v in bm.verts: v.co=V((v.co.x*sc_[0],v.co.y*sc_[1],v.co.z*sc_[2]))+c
    m=bpy.data.meshes.new("j"); bm.to_mesh(m); bm.free()
    for p in m.polygons: p.use_smooth=True
    m.materials.append(mat); o=bpy.data.objects.new("j",m); sc.collection.objects.link(o); SKEL.append(o); return o
def bone(a,b,r):
    tube("b",[[a,a.lerp(b,.12),a.lerp(b,.3),a.lerp(b,.7),a.lerp(b,.88),b]],[[r*1.2,r*1.35,r*.68,r*.68,r*1.2,r*1.05]],BONE,SKEL)
limb={"upperarm":.012,"lowerarm":.0095,"thigh":.018,"calf":.014,"hand":.006,"foot":.012,"ball":.006,"clavicle":.008}
def jh(n): return J[n][0]
for s_ in ("_l","_r"):
    for a,b in (("clavicle","upperarm"),("upperarm","lowerarm"),("lowerarm","hand"),("thigh","calf"),("calf","foot"),("foot","ball")):
        bone(jh(a+s_),jh(b+s_),limb[a])
        ball(jh(b+s_),limb[a]*1.25)
    bone(jh("ball"+s_),J["ball"+s_][1],.005)
    for f in ("thumb","index","middle","ring","pinky"):
        chain=[jh(f"{f}_0{i}{s_}") for i in (1,2,3)]+[J[f"{f}_03{s_}"][1]]
        bone(jh("hand"+s_),chain[0],.0032)
        for a,b in zip(chain,chain[1:]): bone(a,b,.0032)
    ball(jh("upperarm"+s_),.023); ball(jh("thigh"+s_),.028)
spine=[jh("pelvis"),jh("spine_01"),jh("spine_02"),jh("spine_03"),jh("neck_01"),jh("head")]
# vertebrae along the spine
for a,b in zip(spine,spine[1:]):
    n=max(2,int((b-a).length/.028))
    for i in range(n): ball(a.lerp(b,(i+.5)/n),.017,(1.15,1,.55))
# ribcage and pelvis sized from the body itself
def width(z,axis):
    o=V((0,cy,z)); d=V((1,0,0)) if axis==0 else V((0,-1,0))
    hit=torso.ray_cast(o+d*.6,-d,.6)[0]; return abs((hit-o)[axis]) if hit else .1
z0=jh("spine_02").z-.02; z1=jh("neck_01").z-.035
for i in range(9):
    t=i/8; z=z0+(z1-z0)*t
    hw=width(z,0)*.74*(1-.45*max(0,t-.65)/.35); fd=width(z,1)*.72
    back=full.ray_cast(V((0,1,z)),V((0,-1,0)))[0].y-.035
    front_=back-(back-(cy-fd))*(1-.3*max(0,t-.7)/.3); mid=(back+front_)/2; hh=(back-front_)/2
    pts=[V((math.sin(a)*hw, mid+math.cos(a)*hh, z-.025*(1-math.cos(a))/2)) for a in [j/60*6.283 for j in range(61)]]
    tube("rib",[pts],[[.0048]*61],BONE,SKEL)
    if i==0: ribfront=V((0,front_,z-.025))
    if i==8: ribtop=V((0,front_,z-.025))
bone(ribtop,V((0,(ribfront.y+ribtop.y)/2,ribtop.z-(ribtop.z-ribfront.z)*.75)),.009)
phw=abs(jh("thigh_l").x)+(.022 if MAN else .038); pz=jh("thigh_l").z
for s_ in (-1,1):
    pts=[V((s_*.015,cy+.04,pz+.02)),V((s_*phw*.75,cy+.045,pz+.09)),V((s_*phw*1.12,cy,pz+.075)),V((s_*phw*.95,cy-.045,pz+.035)),
         V((s_*.05,cy-.055,pz-.02)),V((s_*.008,cy-.055,pz-.03))]
    tube("pelv",[pts],[[.012,.016,.015,.012,.009,.009]],BONE,SKEL)
    tube("isch",[[V((s_*phw*.95,cy-.02,pz+.02)),V((s_*.045,cy+.02,pz-.05)),V((s_*.008,cy-.05,pz-.03))]],[[.01,.011,.008]],BONE,SKEL)
DARK=clay("socket",(.02,.018,.015),.9)
skc=V((0,ym+.008,EZ+.032))
ball(skc,.072,(.99,1.17,.98))
ball(V((0,ymin+.045,EZ+.008)),.052,(1.05,.62,.8))          # brow / face plate
ball(V((0,ymin+.038,EZ-.055)),.028,(1.1,.75,.95))          # maxilla
for x in (-.042,.042): ball(V((x,ymin+.038,EZ-.028)),.015,(1,.8,.8))
for x in (-.026,.026): ball(V((x,ymin+.012,EZ-.001)),.0155,(1.08,.3,.88),DARK)
ball(V((0,ymin+.014,EZ-.033)),.008,(.85,.35,1.35),DARK)
tube("teeth",[[V((math.sin(a/8*2.4-1.2)*.027,ymin+.034-math.cos(a/8*2.4-1.2)*.018,EZ-.078)) for a in range(9)]],[[.0065]*9],BONE,SKEL)
tube("jaw",[[V((-.05,ym+.005,EZ-.03)),V((-.046,ym-.008,EZ-.08)),V((-.02,ymin+.032,EZ-.103)),V((0,ymin+.027,EZ-.105)),
             V((.02,ymin+.032,EZ-.103)),V((.046,ym-.008,EZ-.08)),V((.05,ym+.005,EZ-.03))]],[[.006,.009,.008,.009,.008,.009,.006]],BONE,SKEL)
# toes
for s_ in ("_l","_r"):
    b0=J["ball"+s_][0]; tip=J["ball"+s_][1]; side_=1 if b0.x>0 else -1
    for k in range(5):
        off=V((side_*(k-1.5)*.017,0,0))
        bone(J["foot"+s_][0].lerp(b0,.45)+off*.45,b0+off,.0042); bone(b0+off,tip+off*1.1+V((0,.006*k,0)),.0032)

# ---------------- render ----------------
sc.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'; prefs.get_devices()
for d in prefs.devices: d.use=d.type=='OPTIX'
sc.cycles.device='GPU'; sc.cycles.samples=32 if QUICK else 128; sc.cycles.use_denoising=True
sc.view_settings.view_transform='AgX'
wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True
bg=wd.node_tree.nodes["Background"]; bg.inputs[0].default_value=(.055,.055,.058,1)
def light(loc,e,size,aim=V((0,0,1.1))):
    l=bpy.data.lights.new("a",'AREA'); l.energy=e; l.size=size
    o=bpy.data.objects.new("a",l); sc.collection.objects.link(o); o.location=loc
    o.rotation_euler=(aim-V(loc)).to_track_quat('-Z','Y').to_euler(); return o
floor=mesh_obj("floor",[(-8,-8,0),(8,-8,0),(8,8,0),(-8,8,0)],[(0,1,2,3)],clay("floor",(.09,.09,.092),.9,0),[],False)
cam=bpy.data.cameras.new("c"); co=bpy.data.objects.new("c",cam); sc.collection.objects.link(co); sc.camera=co
LR=[]
def shot(name,yaw,res=(900,1600),ortho=None,aim=None,dist=4.5,lens=85,film=False,lights=True):
    aim=aim or V((0,0,STATURE/2+.01))
    a=math.radians(yaw); d=V((math.sin(a),-math.cos(a),0))
    co.location=aim+d*dist; co.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
    cam.type='ORTHO' if ortho else 'PERSP'
    if ortho: cam.ortho_scale=ortho
    cam.lens=lens
    for o in LR: bpy.data.objects.remove(o)
    LR.clear()
    R=Matrix.Rotation(a,4,'Z')
    for loc,e,size in (((-1.8,-2.2,2.6),75,1.0),((2.4,-1.6,1.3),18,2.2),((1.3,2.2,2.4),90,.7),((-2,1.6,1.6),35,.8)):
        LR.append(light(R@V(loc),e,size,aim))
    sc.render.resolution_x,sc.render.resolution_y=res
    sc.render.film_transparent=film
    sc.render.image_settings.color_mode='RGBA' if film else 'RGB'
    sc.render.filepath=os.path.join(OUT,name+".png"); bpy.ops.render.render(write_still=True)
def show(objs,v):
    for o in objs: o.hide_render=not v
CL=[body]+CLOTHES+HAIRS
H=1.92
# 1 skeleton, 2 silhouette
show(CL,False); show([floor],False); show(SKEL,True)
for n,y in (("skel_front",0),("skel_side",90)): shot(n,y,ortho=H,film=True)
show(SKEL,False); show(CL,True)
black=bpy.data.materials.new("sil"); black.use_nodes=True
nt=black.node_tree; e=nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value=(.006,.006,.007,1)
nt.links.new(e.outputs[0],nt.nodes["Material Output"].inputs[0])
vl=bpy.context.view_layer; vl.material_override=black
for n,y in (("sil_front",0),("sil_side",90)): shot(n,y,ortho=H,film=True)
vl.material_override=None
# 3 clay
show([floor],True)
if not QUICK:
    for n,y in (("clay_front",0),("clay_side",90),("clay_back",180)): shot(n,y,ortho=H)
shot("clay_34",35,dist=4.6,lens=85,res=(1000,1600))
headc=V((0,hd.y-.01,EZ-.025))
shot("face_34",32,aim=headc,dist=1.25,lens=100,res=(1000,1100))
shot("face_front",0,aim=headc,dist=1.25,lens=100,res=(1000,1100))
if QUICK: shot("clay_back",180,ortho=H)
else: shot("face_side",90,aim=headc,dist=1.25,lens=100,res=(1000,1100))
shot("gameplay",20,aim=V((0,0,1.05)),dist=3.2,lens=35,res=(1600,900))
show(SKEL,False)
# actual rig joints, drawn over the model
RED=bpy.data.materials.new("j_mark"); RED.use_nodes=True
nt=RED.node_tree; e=nt.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value=(1,.25,.02,1)
nt.links.new(e.outputs[0],nt.nodes["Material Output"].inputs[0])
n0=len(SKEL)
for n,(a,b) in J.items():
    if n.lower()=="root": continue
    small=n.split("_")[0] in ("thumb","index","middle","ring","pinky")
    ball(a,.0045 if small else .011,mat=RED)
    pa=rig.data.bones[n].parent
    if pa and pa.name.lower()!="root": tube("l",[[J[pa.name][0],a]],[[.0012 if small else .003]*2],RED,SKEL)
MARK=SKEL[n0:]
show(CL,False); show([floor],False); show(MARK,True)
for n,y in (("rig_front",0),("rig_side",90)): shot(n,y,ortho=H,film=True)
show(MARK,False); show(CL,True); show([floor],True)
for p in ("walk","crouch","reach"):
    pose(p); shot("pose_"+p,35,dist=4.8,lens=85,res=(1000,1600))
    if p=="crouch": shot("pose_crouch_side",90,dist=4.8,lens=85,res=(1000,1600))
pose("rest")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT,WHO+"_rigged_clay.blend"),compress=True)
tris=0
dg=bpy.context.evaluated_depsgraph_get()
for o in CL:
    m=o.evaluated_get(dg).to_mesh(); m.calc_loop_triangles(); tris+=len(m.loop_triangles)
bt=body.evaluated_get(dg).to_mesh()
print(f"STATS {WHO} height_cm={(max(v.co.z for v in bt.vertices)-min(v.co.z for v in bt.vertices))*100:.1f} min_z_cm={min(v.co.z for v in bt.vertices)*100:.2f} bones={len(rig.data.bones)} base_tris={sum(len(p.vertices)-2 for p in me.polygons)} render_tris={tris}")
