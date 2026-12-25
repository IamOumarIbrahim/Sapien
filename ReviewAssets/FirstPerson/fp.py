# fp.py - first-person hold poses.  blender -b --python fp.py -- clay|tex [Item ...]
import bpy, sys, os, math
from mathutils import Vector, Matrix, noise
from bl_ext.blender_org.mpfb.services.humanservice import HumanService
HERE=os.path.dirname(os.path.abspath(__file__)); ART="/home/oumar/Sapien/Prehistoric/ArtSource/Weapons"
args=sys.argv[sys.argv.index("--")+1:]; MODE=args[0]; V=Vector
AIM=(-.22,.9,.3)
# name: grip x along item, axis in view, grip position (x right, y forward, z up), side, finger curl
def it(x=-.1, d=AIM, p=(.17,.5,-.12), side="r", curl=1.0): return dict(x=x,d=d,p=p,side=side,curl=curl)
ITEMS={"FlintSpear":it(-.15),"BoneSpear":it(-.15),"FireHardenedSpear":it(-.15),
 "FlintArrow":it(-.08,curl=1.32),"PoisonArrow":it(-.08,curl=1.32),"FireArrow":it(-.08,curl=1.32),
 "SelfBow":it(0,(.18,.15,.97),(-.13,.55,-.14),"l"),
 "Sling":it(-.5,(.1,.55,-.8),(.15,.46,-.07),curl=1.2),
 "ThrowingStone":it(0,(-.8,.5,.3),(.13,.42,-.06),curl=.55),
 "FlintKnife":it(-.06,(-.3,.75,.58),(.14,.42,-.12))}

def skin_material():
    m=bpy.data.materials.new("skin"); m.use_nodes=True; n,l=m.node_tree.nodes,m.node_tree.links; b=n["Principled BSDF"]
    geo=n.new("ShaderNodeTexCoord")
    def noisefac(s):
        t=n.new("ShaderNodeTexNoise"); t.inputs["Scale"].default_value=s; t.inputs["Detail"].default_value=8; l.new(geo.outputs["Object"],t.inputs["Vector"]); return t.outputs["Fac"]
    r=n.new("ShaderNodeValToRGB"); e=r.color_ramp.elements; e[0].position=.35; e[0].color=(.11,.045,.025,1); e[1].position=.68; e[1].color=(.33,.165,.095,1)
    l.new(noisefac(28),r.inputs[0]); l.new(r.outputs[0],b.inputs["Base Color"]); b.inputs["Roughness"].default_value=.55
    b.inputs["Subsurface Weight"].default_value=.25; b.inputs["Subsurface Scale"].default_value=.006
    bp=n.new("ShaderNodeBump"); bp.inputs["Distance"].default_value=.0012; bp.inputs["Strength"].default_value=.7
    l.new(noisefac(420),bp.inputs["Height"]); l.new(bp.outputs[0],b.inputs["Normal"]); return m

def arm(side, curl, off=.030):
    h=HumanService.create_human(); rig=HumanService.add_builtin_rig(h,"game_engine")
    bpy.context.view_layer.update()
    P=rig.pose.bones; S="_"+side
    head=lambda n: P[n+S].head.copy()
    k=(head("index_01")-head("pinky_01")).normalized(); f=(head("middle_01")-head("hand")).normalized()
    f=(f-k*f.dot(k)).normalized(); n=k.cross(f).normalized()
    if (head("thumb_02")-head("hand")).dot(n)<0: n=-n
    def rot(name, axis, ang):
        pb=P[name+S]; c=pb.head.copy()
        pb.matrix=Matrix.Translation(c)@Matrix.Rotation(ang,4,axis)@Matrix.Translation(-c)@pb.matrix
        bpy.context.view_layer.update()
    sign=1 if (Matrix.Rotation(.3,3,k)@f - f).dot(n)>0 else -1
    for finger,extra in (("index",0),("middle",4),("ring",8),("pinky",10)):
        for seg,deg in (("01",58),("02",78),("03",48)):
            rot(f"{finger}_{seg}", k, sign*math.radians((deg+extra)*curl))
    grip=(head("index_01")+head("pinky_01"))/2 + n*off - f*0.004
    target=grip+n*0.024+k*0.028
    for seg,w in (("01",.55),("02",.7),("03",.6)):
        pb=P[f"thumb_{seg}{S}"]; a=(pb.tail-pb.head).normalized(); b=(target-pb.head).normalized()
        ax=a.cross(b)
        if ax.length>1e-4: rot(f"thumb_{seg}", ax.normalized(), a.angle(b)*w*min(curl,1))
    keep={g.index for g in h.vertex_groups if g.name.endswith(S) and g.name.split("_")[0] in ("lowerarm","hand","thumb","index","middle","ring","pinky")}
    body=h.vertex_groups["body"].index
    good=[any(g.group==body for g in v.groups) and sum(g.weight for g in v.groups if g.group in keep)>.5 for v in h.data.vertices]
    for md in list(h.modifiers):
        if md.type!='ARMATURE': h.modifiers.remove(md)
    if h.data.shape_keys: h.shape_key_clear() if False else None
    me=bpy.data.meshes.new_from_object(h.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    import bmesh
    bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not good[v.index]], context='VERTS')
    mw=h.matrix_world.copy(); bm.transform(mw); bm.to_mesh(me); bm.free()
    bpy.data.objects.remove(h); bpy.data.objects.remove(rig)
    o=bpy.data.objects.new("Arm",me); bpy.context.scene.collection.objects.link(o)
    me.materials.clear(); me.materials.append(skin_material())
    for p in me.polygons: p.use_smooth=True
    s=o.modifiers.new("sub",'SUBSURF'); s.levels=s.render_levels=2
    return o,k,f,grip

def item(name):
    old=set(bpy.data.objects)
    path=f"{HERE}/../FlintKnife/SM_Prop_FlintKnife.fbx" if name=="FlintKnife" else f"{ART}/SM_Weapon_{name}.fbx"
    bpy.ops.import_scene.fbx(filepath=path)
    o=[o for o in set(bpy.data.objects)-old if o.type=='MESH'][0]
    bpy.context.view_layer.update(); o.data.transform(o.matrix_world); o.matrix_world=Matrix()
    base=f"{HERE}/../FlintKnife/textures/T_FlintKnife_" if name=="FlintKnife" else f"{ART}/Textures/T_SM_Weapon_{name}_"
    sfx=("D","R","N") if name=="FlintKnife" else ("BaseColor","Roughness","Normal")
    m=bpy.data.materials.new(name); m.use_nodes=True; n,l=m.node_tree.nodes,m.node_tree.links; b=n["Principled BSDF"]
    for i,s in enumerate(sfx):
        t=n.new("ShaderNodeTexImage"); t.image=bpy.data.images.load(base+s+".png")
        if i: t.image.colorspace_settings.name='Non-Color'
        if i<2: l.new(t.outputs[0], b.inputs["Base Color" if i==0 else "Roughness"])
        else:
            nm=n.new("ShaderNodeNormalMap"); sp=n.new("ShaderNodeSeparateColor"); cb=n.new("ShaderNodeCombineColor"); inv=n.new("ShaderNodeInvert")
            l.new(t.outputs[0],sp.inputs[0]); l.new(sp.outputs[1],inv.inputs["Color"]); l.new(sp.outputs[0],cb.inputs[0]); l.new(inv.outputs[0],cb.inputs[1]); l.new(sp.outputs[2],cb.inputs[2])
            l.new(cb.outputs[0],nm.inputs["Color"]); l.new(nm.outputs[0],b.inputs["Normal"])
    o.data.materials.clear(); o.data.materials.append(m)
    return o

def basis(a,b): return Matrix((a,b,a.cross(b))).transposed()
for name,c in ITEMS.items():
    if len(args)>1 and name not in args[1:]: continue
    bpy.ops.wm.read_homefile(use_empty=True)
    hand,k,f,grip=arm(c["side"],c["curl"],.019 if "Arrow" in name else .030); o=item(name)
    d=V(c["d"]).normalized(); p=V(c["p"])
    R=d.to_track_quat('X','Z').to_matrix()
    zc=sum(v.co.z for v in o.data.vertices if abs(v.co.x-c["x"])<.06)
    cnt=sum(1 for v in o.data.vertices if abs(v.co.x-c["x"])<.06)
    local=V((c["x"],0,zc/cnt if cnt else (.037 if name=="ThrowingStone" else .02)))
    o.matrix_world=Matrix.Translation(p - R@local)@R.to_4x4()
    A=V((.5 if c["side"]=="r" else -.5,-.7,-.5)); A=(A-d*A.dot(d)).normalized()
    Q=basis(d,-A)@basis(k,f).inverted()
    gp=p.copy()
    if name=="ThrowingStone": gp=p+V((.012,-.01,-.035))
    hand.matrix_world=Matrix.Translation(gp - Q@grip)@Q.to_4x4()
    sc=bpy.context.scene
    cam=bpy.data.objects.new("c",bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera=cam
    cam.data.angle=math.radians(70); cam.data.clip_start=.05; cam.rotation_euler=(math.radians(90),0,0)
    sc.render.resolution_x,sc.render.resolution_y=960,540
    out=f"{HERE}/{name}"; os.makedirs(out,exist_ok=True)
    w=bpy.data.worlds.new("w"); sc.world=w; w.use_nodes=True
    bg=w.node_tree.nodes["Background"]; bg.inputs[0].default_value=(.32,.4,.52,1); bg.inputs[1].default_value=.8
    if MODE=="clay":
        sc.render.engine='BLENDER_WORKBENCH'; sh=sc.display.shading
        sh.light,sh.color_type,sh.single_color='STUDIO','SINGLE',(.55,.5,.45); sh.show_cavity=True; sh.cavity_type='BOTH'
    else:
        sun=bpy.data.objects.new("s",bpy.data.lights.new("s",'SUN')); sc.collection.objects.link(sun)
        sun.data.energy=3.5; sun.data.color=(1,.92,.8); sun.rotation_euler=(math.radians(40),math.radians(-30),0)
        sc.render.engine='CYCLES'; sc.cycles.samples=48; sc.cycles.use_denoising=True
        pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='OPTIX'; pr.get_devices()
        for dv in pr.devices: dv.use=dv.type=='OPTIX'
        sc.cycles.device='GPU'
    sc.render.filepath=f"{out}/{MODE}.png"; bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=f"{out}/{name}_{MODE}.blend")
    print("DONE",name)
