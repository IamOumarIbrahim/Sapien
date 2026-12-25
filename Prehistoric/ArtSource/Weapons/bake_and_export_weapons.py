import bpy, os, math

BLEND_PATH = "/home/oumar/Sapien/blender-weapons/prehistoric_weapons.blend"
OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Weapons"
TEX_DIR = os.path.join(OUT_DIR, "Textures")
os.makedirs(TEX_DIR, exist_ok=True)

WEAPONS = [
    ("Throwing Stone",      "SM_Weapon_ThrowingStone",     12000, False),
    ("Fire-Hardened Spear", "SM_Weapon_FireHardenedSpear", 18000, False),
    ("Flint Spear",         "SM_Weapon_FlintSpear",        24000, False),
    ("Bone Spear",          "SM_Weapon_BoneSpear",         24000, False),
    ("Self Bow",            "SM_Weapon_SelfBow",           20000, False),
    ("Flint Arrow",         "SM_Weapon_FlintArrow",        18000, False),
    ("Poison Arrow",        "SM_Weapon_PoisonArrow",       18000, False),
    ("Fire Arrow",          "SM_Weapon_FireArrow",         22000, True),
    ("Sling",               "SM_Weapon_Sling",             24000, False),
]

TEX_RES = 1024

def configure_cycles_gpu():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    sc.render.bake.margin = 6
    sc.render.bake.use_clear = True
    sc.render.bake.use_selected_to_active = False
    # Try GPU (OPTIX / CUDA), fallback to CPU
    try:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for dev_type in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    sc.cycles.device = 'GPU'
                    print(f"CYCLES GPU ENABLED: {dev_type} ({len(gpus)} device(s))")
                    return
            except Exception:
                pass
    except Exception:
        pass
    sc.cycles.device = 'CPU'
    print("CYCLES CPU FALLBACK")

for coll_name, asset_name, target_polys, has_emit in WEAPONS:
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    configure_cycles_gpu()

    coll = bpy.data.collections.get(coll_name)
    if not coll:
        print(f"SKIP MISSING COLLECTION: {coll_name}")
        continue

    # Collect mesh objects in this weapon collection (and any sub-collections)
    def gather_meshes(c):
        res = [o for o in c.objects if o.type == 'MESH']
        for ch in c.children:
            res.extend(gather_meshes(ch))
        return res

    w_meshes = gather_meshes(coll)
    if not w_meshes:
        print(f"SKIP EMPTY COLLECTION: {coll_name}")
        continue

    # Hide everything else, delete unrelated objects to keep scene tiny & fast
    keep_set = set(w_meshes)
    for o in list(bpy.data.objects):
        if o not in keep_set:
            bpy.data.objects.remove(o, do_unlink=True)

    # Apply modifiers & convert to clean mesh before joining
    bpy.ops.object.select_all(action='DESELECT')
    for o in w_meshes:
        o.hide_viewport = False
        o.hide_render = False
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.convert(target='MESH')
        o.select_set(False)

    # Join all parts into one weapon mesh
    bpy.ops.object.select_all(action='DESELECT')
    for o in w_meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = w_meshes[0]
    if len(w_meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = asset_name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Keep world-space procedural coordinates intact BEFORE recentering?
    # Actually procedural materials using Object coords depend on local coords:
    # Center XY and rest Min Z on 0 BEFORE baking so UVs & Object coords are both clean!
    verts = obj.data.vertices
    xs = [v.co.x for v in verts]
    ys = [v.co.y for v in verts]
    zs = [v.co.z for v in verts]
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    min_z = min(zs)
    for v in verts:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= min_z
    obj.data.update()

    # Decimate if very heavy (> target_polys * 1.2)
    cur_polys = len(obj.data.polygons)
    if cur_polys > int(target_polys * 1.2):
        mod = obj.modifiers.new("DecimateGame", 'DECIMATE')
        mod.ratio = max(0.08, min(1.0, target_polys / float(cur_polys)))
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)
        print(f"{asset_name}: decimated {cur_polys} -> {len(obj.data.polygons)} polys")
    else:
        print(f"{asset_name}: kept {cur_polys} polys")

    # Create fresh non-overlapping UV map ("BakeUV") and set it active for baking
    uv_layer = obj.data.uv_layers.new(name="BakeUV")
    obj.data.uv_layers.active = uv_layer
    uv_layer.active_render = True

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.004, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Ensure every material slot has an Image Texture target node for baking
    def bake_channel(suffix, bake_type, colorspace='sRGB'):
        img_name = f"T_{asset_name}_{suffix}"
        img = bpy.data.images.new(img_name, width=TEX_RES, height=TEX_RES, alpha=False, float_buffer=False)
        img.colorspace_settings.name = colorspace
        temp_nodes = []
        for slot in obj.material_slots:
            mat = slot.material
            if not mat:
                continue
            mat.use_nodes = True
            nt = mat.node_tree
            node = nt.nodes.new("ShaderNodeTexImage")
            node.image = img
            for n in nt.nodes:
                n.select = False
            node.select = True
            nt.nodes.active = node
            temp_nodes.append((nt, node))

        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj

        if bake_type == 'DIFFUSE':
            bpy.context.scene.render.bake.use_pass_direct = False
            bpy.context.scene.render.bake.use_pass_indirect = False
            bpy.context.scene.render.bake.use_pass_color = True
            bpy.ops.object.bake(type='DIFFUSE')
        elif bake_type == 'ROUGHNESS':
            bpy.ops.object.bake(type='ROUGHNESS')
        elif bake_type == 'NORMAL':
            bpy.context.scene.render.bake.normal_space = 'TANGENT'
            bpy.context.scene.render.bake.normal_g = 'NEG_Y'  # DirectX/UE5 green channel!
            bpy.ops.object.bake(type='NORMAL')
        elif bake_type == 'EMIT':
            bpy.ops.object.bake(type='EMIT')

        out_path = os.path.join(TEX_DIR, f"{img_name}.png")
        img.filepath_raw = out_path
        img.file_format = 'PNG'
        img.save()

        for nt, node in temp_nodes:
            nt.nodes.remove(node)
        return out_path

    p_diff  = bake_channel("BaseColor", 'DIFFUSE',   'sRGB')
    p_rough = bake_channel("Roughness", 'ROUGHNESS', 'Non-Color')
    p_norm  = bake_channel("Normal",    'NORMAL',    'Non-Color')
    p_emit  = bake_channel("Emissive",  'EMIT',      'sRGB') if has_emit else None

    # Remove old UV maps so only BakeUV remains (UV0 in UE5!)
    for uv in list(obj.data.uv_layers):
        if uv.name != "BakeUV":
            obj.data.uv_layers.remove(uv)

    # Assign 1 clean material slot so UE5 gets 1 clean material per weapon
    obj.data.materials.clear()
    clean_mat = bpy.data.materials.new(f"M_{asset_name}")
    obj.data.materials.append(clean_mat)

    fbx_path = os.path.join(OUT_DIR, f"{asset_name}.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        mesh_smooth_type='FACE',
    )
    print(f"BAKED_AND_EXPORTED {asset_name}: polys={len(obj.data.polygons)}, fbx={fbx_path}")

print("ALL_9_WEAPONS_BAKED_OK")
