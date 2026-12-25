import bpy,mathutils,math
import numpy as np
PACK='/home/oumar/Sapien/Prehistoric/Content/Animals/Raw/Realistic Animated Pack/Realistic Animated Pack.fbx'
# key: (mesh name prefixes, flip)
SP={
 'Boar':(['Boar_Lower'],0),'Deer':(['Deer_M.001_M_Deer'],0),'Wolf':(['Wolf.001'],0),'Ibex':(['MountainGoat Antler_applied'],0),
 'Bear':(['Bear.001'],0),'Hare':(['Rabbit.001'],0),'Hyena':(['Hyena.001'],0),'Lioness':(['Lioness.001'],1),'Sabertooth':(['Lioness.001'],1),
 'Crocodile':(['American_Alligator'],0),'Goose':(['Goose.001'],0),'Porcupine':(['Badger.001'],0),'Fox':(['Fox.001'],0),
}
def load(key,flip=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=PACK)
    pre,f=SP[key]
    if flip is None: flip=f
    ms=[o for o in bpy.data.objects if o.type=='MESH' and any(o.name.startswith(p) for p in pre)]
    for o in ms:
        mw=o.matrix_world.copy(); o.parent=None; o.data.transform(mw); o.matrix_world=mathutils.Matrix()
    for o in list(bpy.data.objects):
        if o not in ms: bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active=ms[0]
    if len(ms)>1: bpy.ops.object.join()
    o=bpy.context.view_layer.objects.active
    co=np.array([v.co[:] for v in o.data.vertices])
    xy=co[:,:2]-co[:,:2].mean(0)
    w,v=np.linalg.eigh(xy.T@xy); ax=v[:,-1]; yaw=math.atan2(ax[1],ax[0])
    o.data.transform(mathutils.Matrix.Rotation(-yaw,4,'Z'))
    co=np.array([v.co[:] for v in o.data.vertices])
    lo,hi=co.min(0),co.max(0); L=hi[0]-lo[0]
    front=co[co[:,0]>hi[0]-0.2*L][:,2].mean(); back=co[co[:,0]<lo[0]+0.2*L][:,2].mean()
    if (back>front)!=bool(flip): o.data.transform(mathutils.Matrix.Rotation(math.pi,4,'Z'))
    co=np.array([v.co[:] for v in o.data.vertices]); lo,hi=co.min(0),co.max(0)
    # centre lateral on the trunk, feet on z=0
    mid=np.median(co[:,1])
    o.data.transform(mathutils.Matrix.Translation((-(lo[0]+hi[0])/2,-mid,-lo[2])))
    o.name=key
    return o
def shot(path,objs,dirv,res=(500,350),scale=1.15):
    sc=bpy.context.scene
    sc.render.engine='BLENDER_WORKBENCH'; sc.display.shading.color_type='TEXTURE'; sc.display.shading.light='STUDIO'
    sc.render.resolution_x,sc.render.resolution_y=res
    if not sc.camera:
        cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; c=bpy.data.objects.new('c',cam); sc.collection.objects.link(c); sc.camera=c
    c=sc.camera
    bpy.context.view_layer.update()
    pts=[o.matrix_world@v.co for o in objs for v in o.data.vertices]
    ctr=sum(pts,mathutils.Vector())/len(pts); size=max(max(p[a] for p in pts)-min(p[a] for p in pts) for a in range(3))
    d=mathutils.Vector(dirv).normalized()
    c.location=ctr+d*30; c.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler(); c.data.ortho_scale=size*scale
    sc.render.filepath=path; bpy.ops.render.render(write_still=True)
