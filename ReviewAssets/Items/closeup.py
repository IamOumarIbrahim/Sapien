# blender -b <final.blend> --python closeup.py -- out.png dx dy dz
import bpy, sys, math
from mathutils import Vector
out, *d = sys.argv[sys.argv.index('--') + 1:]
o = next(o for o in bpy.data.objects if o.name.startswith('SM_Item'))
pts = [o.matrix_world @ Vector(c) for c in o.bound_box]; c = sum(pts, Vector()) / 8; r = max((p - c).length for p in pts)
sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 64
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.5, 0.57, 0.68, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.8
sun = bpy.data.lights.new('s', 'SUN'); sun.energy = 3; s = bpy.data.objects.new('s', sun); sc.collection.objects.link(s); s.rotation_euler = (math.radians(45), 0, math.radians(30))
cam = bpy.data.cameras.new('c'); cam.lens = 70 * float(__import__('os').environ.get('ZOOM', '1')); co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
d = Vector(map(float, d)).normalized(); co.location = c + d * r * 3.6; co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
sc.render.resolution_x, sc.render.resolution_y = 1200, 900; sc.render.filepath = out; bpy.ops.render.render(write_still=True)
