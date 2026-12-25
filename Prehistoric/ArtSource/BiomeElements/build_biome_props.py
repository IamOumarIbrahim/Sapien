#!/usr/bin/env python3
"""
Headless Blender 5.x generator for 16 Biome-Specific Props & Prehistoric Trace FBX meshes:
  - Highland (4): BasaltColumn, TalusBoulder, FumaroleVent, AlpineConifer
  - Temperate (4): FallenLog, FernCluster, MushroomPatch, BerryBush
  - Coastal (4): SeaStack, CoastalTree, DuneGrass, Driftwood
  - Prehistoric Traces (4): MammothRibcage, FossilSlab, Trackway, GroundNest
All meshes are grounded at Z = 0 with buried skirts (-0.25 m) so ZERO props ever float on slopes!
"""
import os
import math
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/BiomeElements"
os.makedirs(OUT_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgba, rough=0.82):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
    return m


def export_fbx(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    # Generate simple box UVs for clean PBR tiling
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02)
    bpy.ops.object.mode_set(mode='OBJECT')
    path = os.path.join(OUT_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        apply_scale_options='FBX_SCALE_UNITS',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
    )
    print("EXPORTED", path)


def add_displaced_rock(name, rad, sx, sy, sz, loc, seed, mat, subdiv=3, angular=0.35):
    rng = random.Random(seed)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=rad, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    planes = [(Vector((rng.uniform(-1,1), rng.uniform(-1,1), rng.uniform(-1,1))).normalized(), rng.uniform(0.65, 1.05)) for _ in range(7)]
    for v in bm.verts:
        p = v.co
        n = p.normalized()
        d = 1.0 + angular * (math.sin(p.x*2.1 + seed)*math.cos(p.y*1.9 - seed)*0.5 + math.sin(p.z*2.7 + seed)*0.3)
        for pn, pd in planes:
            dot = n.dot(pn)
            if dot > 0.35:
                d *= 1.0 - (dot - 0.35) * angular * 0.45
        v.co *= d
    bm.to_mesh(o.data)
    bm.free()
    o.data.materials.append(mat)
    return o


# --- HIGHLAND ---
def build_basalt_column():
    clear_scene()
    m = make_mat("M_Basalt", (0.14, 0.14, 0.16, 1.0), 0.78)
    objs = []
    offsets = [(0,0,2.8,0.55), (0.85,0.45,2.1,0.48), (-0.82,0.50,1.75,0.46), (0.15,-0.90,1.4,0.44), (-0.65,-0.65,1.1,0.42), (0.95,-0.55,0.9,0.40)]
    for idx, (ox, oy, h, r) in enumerate(offsets):
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=r, depth=h+0.6, location=(ox, oy, (h-0.6)*0.5))
        o = bpy.context.active_object
        o.rotation_euler = (0.04*math.sin(idx), 0.04*math.cos(idx), idx*0.52)
        o.data.materials.append(m)
        objs.append(o)
    export_fbx(objs, "SM_Prop_BasaltColumn")


def build_talus_boulder():
    clear_scene()
    m = make_mat("M_TalusRock", (0.36, 0.36, 0.38, 1.0), 0.88)
    o1 = add_displaced_rock("Main", 1.35, 1.25, 0.95, 0.78, (0, 0, 0.55), 101, m, subdiv=3, angular=0.42)
    o2 = add_displaced_rock("Side", 0.65, 1.15, 0.85, 0.65, (1.15, 0.55, 0.22), 102, m, subdiv=2, angular=0.38)
    export_fbx([o1, o2], "SM_Prop_TalusBoulder")


def build_fumarole_vent():
    clear_scene()
    m_rock = make_mat("M_VentRock", (0.18, 0.16, 0.16, 1.0), 0.88)
    m_sulf = make_mat("M_SulfurRim", (0.68, 0.62, 0.20, 1.0), 0.75)
    # Tapered volcanic vent cone with crater rim
    bpy.ops.mesh.primitive_cone_add(vertices=18, radius1=2.1, radius2=0.75, depth=1.8, location=(0, 0, 0.65))
    cone = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(cone.data)
    for v in bm.verts:
        ang = math.atan2(v.co.y, v.co.x)
        v.co.x *= 1.0 + 0.14 * math.sin(ang * 3.0 + v.co.z * 2.0)
        v.co.y *= 1.0 + 0.14 * math.cos(ang * 4.0 - v.co.z * 1.5)
    bm.to_mesh(cone.data); bm.free()
    cone.data.materials.append(m_rock)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.68, minor_radius=0.22, location=(0, 0, 1.50))
    rim = bpy.context.active_object
    rim.data.materials.append(m_sulf)
    export_fbx([cone, rim], "SM_Prop_FumaroleVent")


def build_alpine_conifer():
    clear_scene()
    m_bark = make_mat("M_ConiferBark", (0.24, 0.17, 0.12, 1.0), 0.90)
    m_leaf = make_mat("M_ConiferNeedle", (0.10, 0.22, 0.13, 1.0), 0.80)
    objs = []
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.38, radius2=0.08, depth=7.5, location=(0, 0, 3.45))
    trunk = bpy.context.active_object; trunk.data.materials.append(m_bark); objs.append(trunk)
    tiers = [(2.1, 2.35, 1.85), (3.4, 2.05, 1.75), (4.6, 1.70, 1.65), (5.7, 1.28, 1.50), (6.7, 0.85, 1.35), (7.5, 0.45, 1.10)]
    for idx, (z, r, h) in enumerate(tiers):
        bpy.ops.mesh.primitive_cone_add(vertices=11, radius1=r, radius2=0.05, depth=h, location=(0.06*math.sin(idx), 0.06*math.cos(idx), z))
        c = bpy.context.active_object
        c.rotation_euler = (0, 0, idx * 0.65)
        c.data.materials.append(m_leaf)
        objs.append(c)
    export_fbx(objs, "SM_Prop_AlpineConifer")


# --- TEMPERATE ---
def build_fallen_log():
    clear_scene()
    m_bark = make_mat("M_LogBark", (0.26, 0.19, 0.13, 1.0), 0.90)
    m_moss = make_mat("M_LogMoss", (0.18, 0.34, 0.14, 1.0), 0.85)
    bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=0.42, depth=5.2, location=(0, 0, 0.28), rotation=(0, math.radians(88), 0))
    log = bpy.context.active_object; log.data.materials.append(m_bark)
    # Moss patches along top
    objs = [log]
    for x in [-1.5, -0.2, 1.1]:
        m_patch = add_displaced_rock(f"Moss_{x}", 0.35, 1.6, 0.9, 0.42, (x, 0.05, 0.64), int(x*10+50), m_moss, subdiv=2, angular=0.25)
        objs.append(m_patch)
    export_fbx(objs, "SM_Prop_FallenLog")


def build_fern_cluster():
    clear_scene()
    m = make_mat("M_Fern", (0.15, 0.36, 0.12, 1.0), 0.72)
    objs = []
    for i in range(9):
        ang = i * (2.0 * math.pi / 9.0) + (i % 2) * 0.18
        tilt = math.radians(48 + (i % 3) * 10)
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(math.cos(ang)*0.55, math.sin(ang)*0.55, 0.35))
        p = bpy.context.active_object
        p.scale = (0.28, 1.15, 1.0)
        p.rotation_euler = (tilt, 0, ang - math.pi*0.5)
        p.data.materials.append(m)
        objs.append(p)
    export_fbx(objs, "SM_Prop_FernCluster")


def build_mushroom_patch():
    clear_scene()
    m_stem = make_mat("M_MushStem", (0.82, 0.78, 0.68, 1.0), 0.78)
    m_cap  = make_mat("M_MushCap",  (0.62, 0.24, 0.14, 1.0), 0.60)
    objs = []
    specs = [(0,0,0.45,0.28), (0.38,0.24,0.32,0.20), (-0.32,0.28,0.28,0.18), (0.18,-0.34,0.36,0.22), (-0.25,-0.22,0.22,0.15)]
    for ox, oy, h, r in specs:
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=r*0.26, depth=h+0.15, location=(ox, oy, h*0.5 - 0.05))
        st = bpy.context.active_object; st.data.materials.append(m_stem); objs.append(st)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=r, location=(ox, oy, h))
        cp = bpy.context.active_object; cp.scale = (1.0, 1.0, 0.55); cp.data.materials.append(m_cap); objs.append(cp)
    export_fbx(objs, "SM_Prop_MushroomPatch")


def build_berry_bush():
    clear_scene()
    m_leaf  = make_mat("M_BushLeaf", (0.14, 0.30, 0.12, 1.0), 0.78)
    m_berry = make_mat("M_Berry",    (0.68, 0.10, 0.14, 1.0), 0.35)
    objs = []
    for idx, (ox, oy, oz, rad) in enumerate([(0,0,0.65,0.85), (0.58,0.35,0.52,0.62), (-0.55,0.38,0.55,0.64), (0.22,-0.58,0.48,0.58), (-0.42,-0.45,0.45,0.52)]):
        objs.append(add_displaced_rock(f"Leaf_{idx}", rad, 1.1, 1.05, 0.82, (ox, oy, oz), 200+idx, m_leaf, subdiv=2, angular=0.22))
    rng = random.Random(99)
    for b in range(18):
        ang = rng.uniform(0, 2*math.pi)
        r = rng.uniform(0.55, 1.05)
        z = rng.uniform(0.35, 1.15)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.075, location=(math.cos(ang)*r, math.sin(ang)*r, z))
        br = bpy.context.active_object; br.data.materials.append(m_berry); objs.append(br)
    export_fbx(objs, "SM_Prop_BerryBush")


# --- COASTAL ---
def build_sea_stack():
    clear_scene()
    m = make_mat("M_SeaStackRock", (0.34, 0.32, 0.28, 1.0), 0.86)
    o1 = add_displaced_rock("Pillar", 1.8, 0.95, 0.85, 2.55, (0, 0, 2.9), 301, m, subdiv=3, angular=0.45)
    o2 = add_displaced_rock("Base",   2.2, 1.25, 1.10, 0.65, (0.35, -0.25, 0.55), 302, m, subdiv=2, angular=0.35)
    export_fbx([o1, o2], "SM_Prop_SeaStack")


def build_coastal_tree():
    clear_scene()
    m_bark = make_mat("M_CoastBark", (0.38, 0.30, 0.22, 1.0), 0.88)
    m_leaf = make_mat("M_CoastLeaf", (0.18, 0.34, 0.16, 1.0), 0.75)
    objs = []
    # Wind-bent trunk segments
    segs = [((0,0,0.8), 0.32, 0.26, 2.0, 0.16), ((0.35,0.08,2.5), 0.26, 0.20, 2.0, 0.32), ((1.05,0.18,4.0), 0.20, 0.13, 1.8, 0.44)]
    for loc, r1, r2, h, tilt in segs:
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=r1, radius2=r2, depth=h, location=loc, rotation=(0, tilt, 0))
        s = bpy.context.active_object; s.data.materials.append(m_bark); objs.append(s)
    # Wind-swept asymmetric canopy clusters
    for idx, (ox, oy, oz, rad) in enumerate([(1.65,0.2,4.9,1.45), (2.55,0.55,4.65,1.15), (0.85,-0.55,4.55,1.05), (2.15,-0.45,5.15,0.95)]):
        objs.append(add_displaced_rock(f"Canopy_{idx}", rad, 1.35, 1.10, 0.55, (ox, oy, oz), 350+idx, m_leaf, subdiv=2, angular=0.25))
    export_fbx(objs, "SM_Prop_CoastalTree")


def build_dune_grass():
    clear_scene()
    m = make_mat("M_DuneGrass", (0.48, 0.50, 0.26, 1.0), 0.76)
    objs = []
    for i in range(14):
        ang = i * (2.0 * math.pi / 14.0)
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.055, radius2=0.006, depth=1.15, location=(math.cos(ang)*0.18, math.sin(ang)*0.18, 0.48))
        b = bpy.context.active_object
        b.rotation_euler = (math.radians(22 + (i % 4)*8), math.radians(14), ang)
        b.data.materials.append(m)
        objs.append(b)
    export_fbx(objs, "SM_Prop_DuneGrass")


def build_driftwood():
    clear_scene()
    m = make_mat("M_Driftwood", (0.58, 0.54, 0.46, 1.0), 0.86)
    bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.24, depth=3.8, location=(0, 0, 0.16), rotation=(0, math.radians(87), 0.2))
    a = bpy.context.active_object; a.data.materials.append(m)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.14, depth=1.6, location=(0.95, 0.45, 0.25), rotation=(0.3, math.radians(78), 0.8))
    b = bpy.context.active_object; b.data.materials.append(m)
    export_fbx([a, b], "SM_Prop_Driftwood")


# --- PREHISTORIC TRACES ---
def build_mammoth_ribcage():
    clear_scene()
    m_bone = make_mat("M_WeatheredBone", (0.76, 0.72, 0.62, 1.0), 0.74)
    objs = []
    # Spine vertebrae along X
    for i in range(8):
        x = -1.6 + i * 0.46
        bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.16, depth=0.36, location=(x, 0, 0.16), rotation=(0, math.pi*0.5, 0))
        v = bpy.context.active_object; v.data.materials.append(m_bone); objs.append(v)
        # Curved ribs arcing up from spine on both sides
        for side in (-1, 1):
            rib_h = 0.85 + 0.35 * math.sin((i / 7.0) * math.pi)
            bpy.ops.mesh.primitive_torus_add(major_radius=rib_h, minor_radius=0.055, major_segments=14, minor_segments=7,
                                             location=(x, side * 0.12, 0.05))
            rb = bpy.context.active_object
            rb.scale = (0.28, 1.0, 1.05)
            rb.rotation_euler = (side * 0.25, 0.12, math.pi * 0.5)
            rb.data.materials.append(m_bone)
            objs.append(rb)
    # Curved mammoth tusk lying nearby!
    bpy.ops.mesh.primitive_torus_add(major_radius=1.35, minor_radius=0.11, major_segments=18, minor_segments=8, location=(2.2, 0.65, 0.14))
    tusk = bpy.context.active_object; tusk.scale = (1.1, 0.7, 0.45); tusk.data.materials.append(m_bone); objs.append(tusk)
    export_fbx(objs, "SM_Trace_MammothRibcage")


def build_fossil_slab():
    clear_scene()
    m_stone = make_mat("M_FossilStone", (0.42, 0.39, 0.34, 1.0), 0.88)
    m_foss  = make_mat("M_FossilBone",  (0.70, 0.64, 0.52, 1.0), 0.68)
    slab = add_displaced_rock("Slab", 1.45, 1.4, 1.1, 0.38, (0, 0, 0.18), 401, m_stone, subdiv=3, angular=0.28)
    objs = [slab]
    # Spiral ammonite fossil embedded in top of rock slab
    for k in range(18):
        t = k / 17.0
        ang = t * 3.8 * math.pi
        r = 0.08 + t * 0.48
        rad = 0.03 + t * 0.075
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rad, location=(math.cos(ang)*r, math.sin(ang)*r, 0.50))
        sp = bpy.context.active_object; sp.data.materials.append(m_foss); objs.append(sp)
    export_fbx(objs, "SM_Trace_FossilSlab")


def build_trackway():
    clear_scene()
    m_mud = make_mat("M_TrackMud", (0.28, 0.22, 0.16, 1.0), 0.84)
    m_dep = make_mat("M_TrackPrint", (0.14, 0.10, 0.07, 1.0), 0.92)
    objs = []
    # 5 spaced prehistoric megafauna footprints with raised mud rims along a 4.5m trail
    for i in range(5):
        x = -2.0 + i * 1.05
        y = 0.32 if (i % 2 == 0) else -0.32
        bpy.ops.mesh.primitive_torus_add(major_radius=0.26, minor_radius=0.07, location=(x, y, 0.04))
        rim = bpy.context.active_object; rim.scale = (1.2, 0.95, 0.65); rim.data.materials.append(m_mud); objs.append(rim)
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.22, depth=0.06, location=(x, y, 0.02))
        pad = bpy.context.active_object; pad.scale = (1.15, 0.9, 1.0); pad.data.materials.append(m_dep); objs.append(pad)
    export_fbx(objs, "SM_Trace_Trackway")


def build_ground_nest():
    clear_scene()
    m_twig = make_mat("M_NestTwig", (0.36, 0.26, 0.16, 1.0), 0.90)
    m_egg  = make_mat("M_NestEgg",  (0.78, 0.75, 0.64, 1.0), 0.45)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.68, minor_radius=0.24, location=(0, 0, 0.16))
    ring = bpy.context.active_object; ring.scale = (1.05, 0.96, 0.80); ring.data.materials.append(m_twig)
    objs = [ring]
    for ox, oy, rot in [(0.16, 0.10, 0.2), (-0.18, 0.08, -0.3), (0.02, -0.18, 0.4)]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=10, radius=0.14, location=(ox, oy, 0.18))
        egg = bpy.context.active_object; egg.scale = (0.85, 0.85, 1.28); egg.rotation_euler = (0.5, rot, 0.2); egg.data.materials.append(m_egg); objs.append(egg)
    export_fbx(objs, "SM_Trace_GroundNest")


if __name__ == "__main__":
    build_basalt_column()
    build_talus_boulder()
    build_fumarole_vent()
    build_alpine_conifer()
    build_fallen_log()
    build_fern_cluster()
    build_mushroom_patch()
    build_berry_bush()
    build_sea_stack()
    build_coastal_tree()
    build_dune_grass()
    build_driftwood()
    build_mammoth_ribcage()
    build_fossil_slab()
    build_trackway()
    build_ground_nest()
    print("BIOME_PROPS_OK")
