import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from creature_common import *
POSES=[('Idle',1),('Walk',8),('Walk',18),('Run',4),('Run',10),('Graze',90),('Attack',15),('Death',46),('Sleep',1)]
for k in sys.argv[sys.argv.index('--')+1:]:
    bpy.ops.wm.open_mainfile(filepath=f'/tmp/sap/{k}.blend')
    a=bpy.data.objects['Armature']; o=bpy.data.objects[f'SK_{k}']; sc=bpy.context.scene
    sc.render.engine='BLENDER_WORKBENCH'; sc.display.shading.color_type='TEXTURE'; sc.render.film_transparent=True
    sc.render.resolution_x,sc.render.resolution_y=420,300
    cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; c=bpy.data.objects.new('c',cam); sc.collection.objects.link(c); sc.camera=c
    co=[v.co for v in o.data.vertices]
    lo=[min(v[i] for v in co) for i in range(3)]; hi=[max(v[i] for v in co) for i in range(3)]
    size=max(hi[0]-lo[0], (hi[2]-lo[2])*1.4)
    c.location=((lo[0]+hi[0])/2,-3000,(lo[2]+hi[2])/2); c.rotation_euler=(math.pi/2,0,0); cam.ortho_scale=size*1.15; cam.clip_end=1e6
    # ground line
    me=bpy.data.meshes.new('g'); me.from_pydata([(-size,-1,0),(size,-1,0),(size,-1,-size*.012),(-size,-1,-size*.012)],[],[(0,1,2,3)]); g=bpy.data.objects.new('g',me); sc.collection.objects.link(g)
    for n,f in POSES:
        a.animation_data.action=bpy.data.actions[n]
        if a.animation_data.action_suitable_slots: a.animation_data.action_slot=a.animation_data.action_suitable_slots[0]
        sc.frame_set(f); sc.render.filepath=f'/tmp/sap/p_{k}_{n}{f:03d}.png'; bpy.ops.render.render(write_still=True)
