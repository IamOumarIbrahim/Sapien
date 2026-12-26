"""Anatomical joint limits for the MPFB game_engine rig (degrees, typical adult clinical ranges).
One table for every body: variants differ in shape, never in how joints move.
Axes: flex = local X, side (abduction / deviation) = local Z, twist = local Y."""
import bpy, math, json
from mathutils import Vector as V, Matrix

#       flex (min,max)  side (min,max)  twist (min,max)
# Adult values: CDC normal joint ROM study (ages 20-44) and AAOS; spine and neck split across the rig's bones.
ROM = {
 "spine_01": ((-10,30), (-12,12), (-5,5)),
 "spine_02": ((-8,20),  (-10,10), (-10,10)),
 "spine_03": ((-7,10),  (-8,8),   (-20,20)),
 "neck_01":  ((-35,30), (-25,25), (-45,45)),
 "head":     ((-20,20), (-15,15), (-30,30)),
 "clavicle": ((-20,25), (-8,40),  (-10,10)),
 "upperarm": ((-55,170),(-30,150),(-70,90)),
 "lowerarm": ((0,145),  (0,0),    (-80,80)),   # elbow hinge; twist = pronation / supination
 "hand":     ((-70,75), (-35,20), (0,0)),      # side: + radial, - ulnar
 "thigh":    ((-18,130),(-25,40), (-45,40)),
 "calf":     ((0,140),  (0,0),    (0,0)),      # knee: no hyperextension
 "foot":     ((-55,14), (-20,30), (-10,10)),   # + dorsiflexion
 "ball":     ((-40,65), (0,0),    (0,0)),
 "finger_01":((-20,90), (-20,20), (0,0)),
 "finger_02":((0,100),  (0,0),    (0,0)),
 "finger_03":((-5,80),  (0,0),    (0,0)),
 "thumb_01": ((-15,50), (-20,40), (-10,10)),
 "thumb_02": ((0,60),   (0,0),    (0,0)),
 "thumb_03": ((-10,80), (0,0),    (0,0)),
}
FINGERS=("index","middle","ring","pinky")

def key_of(name):
    p=name.split("_")
    if p[0] in FINGERS: return "finger_"+p[1]
    if p[0]=="thumb": return "thumb_"+p[1]
    if name.startswith(("spine","neck")) or name=="head": return name
    return p[0]

def _frames(J):
    """per bone: (direction that positive flex moves toward, direction positive side moves toward)"""
    fwd,back,up=V((0,-1,0)),V((0,1,0)),V((0,0,1))
    out={}
    for n in J:
        k=key_of(n)
        if k not in ROM: continue
        side=1 if J[n][0].x>0 else -1
        lat=V((side,0,0))
        if k.startswith(("spine","neck")) or k=="head": out[n]=(fwd,V((1,0,0)))
        elif k=="clavicle": out[n]=(fwd,up)
        elif k in ("upperarm","thigh","lowerarm"): out[n]=(fwd,lat)
        elif k=="calf": out[n]=(back,lat)
        elif k=="foot": out[n]=(up,up)          # inversion handled by twist-free side axis
        elif k=="ball": out[n]=(up,lat)
        else:                                    # hand and fingers: flex toward the palm
            s="_l" if n.endswith("_l") else "_r"
            h=J["hand"+s][0]; idx=J["index_01"+s][0]; pk=J["pinky_01"+s][0]
            palm=(idx-h).cross(pk-h).normalized()
            if palm.dot(V((-side,0,-1)))<0: palm=-palm
            out[n]=(palm,(idx-pk).normalized())
    return out

def apply(rig):
    J={b.name:(b.head_local.copy(),b.tail_local.copy()) for b in rig.data.bones}
    F=_frames(J)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for n,(flexdir,_) in F.items():
        e=rig.data.edit_bones[n]; d=(e.tail-e.head).normalized()
        z=flexdir-d*flexdir.dot(d)
        if z.length<.2: z=V((0,-1,0))-d*(-d.y)
        e.align_roll(z.normalized())             # local X becomes the flexion hinge
    bpy.ops.object.mode_set(mode='OBJECT')
    report={}
    for n,(flexdir,sidedir) in F.items():
        k=key_of(n); b=rig.data.bones[n]; M=b.matrix_local.to_3x3()
        X,Y,Z=M.col[0].normalized(),M.col[1].normalized(),M.col[2].normalized()
        def sign(axis,want):
            return 1 if (Matrix.Rotation(.1,3,axis)@Y-Y).dot(want)>=0 else -1
        sx=sign(X,flexdir); sz=sign(Z,sidedir)
        side=1 if b.head_local.x>0 else -1
        st=1 if (Matrix.Rotation(.1,3,Y)@V((0,-1,0))).x*side<=0 else -1   # + = internal rotation
        # angle already present in the rest pose (A-pose), so limits are measured from anatomical zero
        rest_f=rest_s=0.0
        if k in ("lowerarm","calf","finger_02","finger_03","thumb_02","thumb_03"):
            pd=(b.parent.tail_local-b.parent.head_local) if k.startswith(("finger","thumb")) else (b.head_local-b.parent.head_local)
            pd.normalize()
            a=pd-X*pd.dot(X); c=Y-X*Y.dot(X)
            ang=math.degrees(a.angle(c,0))
            rest_f=ang if (c-a*c.normalized().dot(a.normalized())).dot(flexdir)>=0 else -ang
        if k in ("upperarm","thigh"):
            rest_s=math.degrees(math.atan2(abs(Y.x),-Y.z))*(1 if Y.x*side>0 else -1)
        lims=[]
        for (lo,hi),s,rest in zip(ROM[k],(sx,sz,st),(rest_f,rest_s,0.0)):
            lo,hi=lo-rest,hi-rest
            lo,hi=min(lo,0),max(hi,0)             # rest pose is always legal
            lims.append((lo,hi) if s>0 else (-hi,-lo))
        pb=rig.pose.bones[n]; pb.rotation_mode='XYZ'
        c=pb.constraints.new('LIMIT_ROTATION'); c.name="anatomy"; c.owner_space='LOCAL'
        (x0,x1),(z0,z1),(y0,y1)=lims
        for ax,lo,hi in (("x",x0,x1),("y",y0,y1),("z",z0,z1)):
            setattr(c,"use_limit_"+ax,True)
            setattr(c,"min_"+ax,math.radians(lo)); setattr(c,"max_"+ax,math.radians(hi))
        pb.lock_location=(True,True,True)
        report[n]={"rest_flex":round(rest_f,1),"rest_side":round(rest_s,1),"local_x":lims[0],"local_z":lims[1],"local_y":lims[2]}
    bpy.context.view_layer.update()
    return report

def verify(rig):
    """drive every joint far past its range and measure what actually comes out"""
    bad=[]; n_tests=0
    for pb in rig.pose.bones:
        c=pb.constraints.get("anatomy")
        if not c: continue
        for i,ax in enumerate("xyz"):
            for push in (-1,1):
                pb.matrix_basis=Matrix(); e=[0,0,0]; e[i]=getattr(c,("min_" if push<0 else "max_")+ax)+push*math.radians(25); pb.rotation_euler=e
                bpy.context.view_layer.update()
                got=rig.convert_space(pose_bone=pb,matrix=pb.matrix,from_space='POSE',to_space='LOCAL').to_euler('XYZ')[i]
                want=getattr(c,("min_" if push<0 else "max_")+ax); n_tests+=1
                if abs(got-want)>math.radians(1): bad.append((pb.name,ax,round(math.degrees(got),1),round(math.degrees(want),1)))
        pb.matrix_basis=Matrix()
    bpy.context.view_layer.update()
    return n_tests,bad

def export(path):
    json.dump({"units":"degrees from anatomical zero","order":["flex","side","twist"],"joints":ROM},open(path,"w"),indent=1)
