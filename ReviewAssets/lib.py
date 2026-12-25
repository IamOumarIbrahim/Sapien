import bpy, bmesh, math, random, os
from mathutils import Vector, noise
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
def obj(name, bm, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = smooth
    return o

def tube(name, pts, radii, sides=12, bark=0.0):
    bm = bmesh.new(); rings = []
    for k, p in enumerate(pts):
        d = (pts[min(k+1, len(pts)-1)] - pts[max(k-1, 0)]).normalized()
        u = d.orthogonal().normalized() if k == 0 else (u - d*u.dot(d)).normalized()
        v = d.cross(u)
        ring = []
        for s in range(sides):
            a = 2*math.pi*s/sides
            r = radii[k]*(1 + bark*noise.noise(Vector((s*1.7, k*0.45, len(name)))))
            ring.append(bm.verts.new(p + (u*math.cos(a) + v*math.sin(a))*r))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for s in range(sides):
            bm.faces.new((a[s], a[(s+1)%sides], b[(s+1)%sides], b[s]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    return obj(name, bm)


def finish(OUT, NAME, VIEW):
    bpy.ops.wm.save_as_mainfile(filepath=f"{OUT}/{NAME}_clay.blend")
    # ---- clay renders
    sc = bpy.context.scene
    clay = bpy.data.materials.new("Clay"); clay.use_nodes = True
    b = clay.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.42, 0.33, 0.27, 1); b.inputs["Roughness"].default_value = 0.85
    for o in sc.collection.objects:
        o.data.materials.clear(); o.data.materials.append(clay)
    bpy.ops.mesh.primitive_plane_add(size=30); bpy.context.object.data.materials.append(clay)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.55, 0.62, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    sun = bpy.data.lights.new("s", 'SUN'); sun.energy = 3.2; sun.angle = 0.03
    so = bpy.data.objects.new("s", sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(52), 0, math.radians(-38))
    cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
    try:
        p = bpy.context.preferences.addons['cycles'].preferences
        p.compute_device_type = 'OPTIX'; p.get_devices()
        for d in p.devices: d.use = d.type == 'OPTIX'
        sc.cycles.device = 'GPU'
    except Exception as e: print("CPU fallback", e)
    sc.render.resolution_x, sc.render.resolution_y = 900, 700
    for name, pos, tgt, lens in (("front", (0.8, -7.2, 1.7), (0, 0, 1.3), 45), ("back", (-4.5, 5.4, 2.6), (0, 0, 1.2), 45),
                                 ("aerial", (3.2, -3.6, 6.6), (0, 0, 0.8), 45), ("close", (1.5, -3.3, 1.0), (0.2, -1.4, 0.65), 40)):
        pos, tgt = Vector(pos)*VIEW, Vector(tgt)*VIEW; co.location = pos; cam.lens = lens
        co.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = f"{OUT}/clay_{name}.png"; bpy.ops.render.render(write_still=True)

def limb(name, pts, rad, sides=14, bark=0.12): return tube(name, pts, rad, sides, bark)
def stake(name, a, b, r, tip=0.28):
    """rough log from a to b with a hand-hewn point (separate pale-wood part sharing the end ring)"""
    d=(b-a).normalized(); sh=b-d*tip; pts=[]
    for k in range(17):
        t=k/16; w=Vector((noise.noise(Vector((a.x*5,t*3,1))), noise.noise(Vector((t*3,a.y*5,4))), 0))*0.012*math.sin(math.pi*t)
        pts.append(a.lerp(sh,t)+w)
    fine=[]
    for k in range(16):
        for q in range(4): fine.append(pts[k].lerp(pts[k+1], q/4))
    fine.append(pts[16])
    lo=limb("Pole_"+name, fine, [r*(1.08-0.08*k/64) for k in range(65)], 40, 0.07)
    u=d.orthogonal().normalized(); v=d.cross(u)
    for vert in lo.data.vertices:            # long bark furrows
        rel=vert.co-a; along=rel.dot(d); radial=rel-d*along
        if radial.length>r*0.3:
            n=noise.noise(Vector((vert.co.x*60, vert.co.y*60, vert.co.z*60))-d*along*52)
            vert.co+=radial.normalized()*r*(0.13*(abs(n)**0.6)-0.06)
    for k in range(random.randint(1,3)):     # sawn-off branch stubs
        t=random.uniform(0.2,0.85); ang_=random.uniform(0,6.28); out=u*math.cos(ang_)+v*math.sin(ang_)
        p=a.lerp(sh,t); tube(f"Pole_{name}_knot{k}", [p+out*r*0.7, p+out*r*1.12+d*0.012, p+out*r*1.28+d*0.022], [r*0.3, r*0.22, r*0.17], 9, 0.2)
    o=tube("Tip_"+name, [sh-d*0.004, sh+d*tip*0.3, sh+d*tip*0.65, sh+d*tip*0.9, b], [r*1.01, r*0.72, r*0.4, r*0.15, 0.003], 7, 0.16)
    for p in o.data.polygons: p.use_smooth=False
def coil(name, c, axis, rad, width=0.09, turns=7, cr=0.008):
    axis=axis.normalized(); u=axis.orthogonal().normalized(); v=axis.cross(u); n=turns*24
    tube("Rope_"+name,[c+axis*width*(k/n-0.5)+(u*math.cos(k/24*2*math.pi)+v*math.sin(k/24*2*math.pi))*rad for k in range(n+1)],[cr]*(n+1),7)
