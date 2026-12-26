"""Imports CampProps/*.fbx into /Game/Environment/CampProps with one material per surface."""
import glob
import os

import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
DST = "/Game/Environment/CampProps"
TEX = "/Game/Environment/Materials/Textures"
SRC = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "ArtSource/BiomeElements/CampProps")
MP = unreal.MaterialProperty

# surface: tint (linear), texture set, texture repeats per metre, roughness, contrast, two sided
ROCK, SAND, FLOOR, ASH, MUD = "Highland_Rock", "Coastal_Sand", "Temperate_ForestFloor", "Highland_VolcanicAsh", "Bank_Mud"
S = {
    "Stone": ((.17, .15, .13), ROCK, 1.2, .82, .8, False), "Cliff": ((.16, .14, .12), ROCK, .45, .86, 1.0, False),
    "WetStone": ((.07, .065, .055), ROCK, 1.5, .22, .7, False), "Ash": ((.16, .15, .14), ASH, 1.5, .95, .6, False),
    "Char": ((.016, .013, .011), ASH, 3.0, .6, .8, False), "Wood": ((.10, .058, .030), FLOOR, 2.5, .85, .5, False),
    "Heartwood": ((.36, .22, .11), SAND, 3.0, .75, .5, False), "Driftwood": ((.30, .26, .21), ROCK, 2.0, .8, .45, False),
    "Bone": ((.52, .45, .32), SAND, 2.0, .55, .35, False), "Antler": ((.30, .21, .12), SAND, 2.5, .6, .4, False),
    "Shell": ((.55, .44, .34), SAND, 6.0, .35, .3, True), "ShellDark": ((.10, .085, .085), SAND, 4.0, .4, .5, True),
    "Flint": ((.09, .08, .07), ROCK, 4.0, .3, .6, False), "Obsidian": ((.010, .010, .012), ROCK, 1.0, .09, .35, False),
    "Earth": ((.055, .038, .022), FLOOR, 2.0, .95, .8, False), "Hide": ((.10, .048, .02), MUD, 1.5, .75, .45, True), "Fur": ((.075, .045, .025), FLOOR, 6.0, .95, .9, True),
    "Straw": ((.36, .26, .09), SAND, 4.0, .8, .4, True), "DriedFish": ((.24, .13, .055), MUD, 5.0, .4, .5, False),
    "Kelp": ((.045, .050, .008), MUD, 3.0, .18, .5, True), "Reed": ((.20, .21, .065), SAND, 2.0, .7, .3, True),
    "Seed": ((.13, .07, .03), FLOOR, 8.0, .9, .8, False), "Marram": ((.30, .29, .12), SAND, 2.0, .7, .3, True),
    "Herb": ((.075, .17, .055), FLOOR, 3.0, .65, .4, True), "Water": ((.006, .014, .012), None, 1.0, .02, 0, False),
}
THIN = ("Kelp", "Reed", "Marram", "Herb")


def material(name):
    path = f"{DST}/M_Camp_{name}"
    if eal.does_asset_exist(path):
        return eal.load_asset(path)
    tint, tex, rep, rough, contrast, two = S[name]
    m = at.create_asset(f"M_Camp_{name}", DST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("two_sided", two)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    m.set_editor_property("used_with_nanite", True)
    if name in THIN:
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    node = lambda cls, **p: _node(m, cls, p)
    col = node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(*tint, 1))
    if tex:
        uv = node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=0, u_tiling=rep, v_tiling=rep)
        d = node(unreal.MaterialExpressionTextureSample, texture=eal.load_asset(f"{TEX}/T_{tex}_Diff"))
        nm = node(unreal.MaterialExpressionTextureSample, texture=eal.load_asset(f"{TEX}/T_{tex}_Norm"),
                  sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        obj = node(unreal.MaterialExpressionTextureObject, texture=eal.load_asset(f"{TEX}/T_{tex}_Diff"))
        for n_ in (d, nm):
            mel.connect_material_expressions(uv, "", n_, "UVs")
        ins = []
        for n_ in ("C", "D", "T", "P"):
            i = unreal.CustomInput()
            i.set_editor_property("input_name", n_)
            ins.append(i)
        c = node(unreal.MaterialExpressionCustom, inputs=ins, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3, code=f"""
float3 L = float3(0.3, 0.59, 0.11);
float mean = dot(Texture2DSampleLevel(T, TSampler, float2(0.5, 0.5), 16.0).rgb, L);
float k = lerp(1.0, clamp(dot(D, L)/max(mean, 0.01), 0.35, 2.0), {contrast:.2f});
// broad blotches so large pieces are not one tone
float b = sin(P.x*0.031 + sin(P.z*0.047))*sin(P.y*0.027 + P.z*0.019);
return C * k * (1.0 + 0.18*b);""")
        for src, out, pin in ((col, "", "C"), (d, "RGB", "D"), (obj, "", "T"), (node(unreal.MaterialExpressionWorldPosition), "", "P")):
            mel.connect_material_expressions(src, out, c, pin)
        col = c
        mel.connect_material_property(nm, "RGB", MP.MP_NORMAL)
    mel.connect_material_property(col, "", MP.MP_BASE_COLOR)
    mel.connect_material_property(node(unreal.MaterialExpressionConstant, r=rough), "", MP.MP_ROUGHNESS)
    if name in THIN:
        t = node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(tint[0] * 1.6, tint[1] * 1.5, tint[2] * .6, 1))
        mel.connect_material_property(t, "", MP.MP_SUBSURFACE_COLOR)
    mel.recompile_material(m)
    eal.save_loaded_asset(m)
    return m


def _node(m, cls, props):
    n = mel.create_material_expression(m, cls, -600, 0)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


for f in sorted(glob.glob(SRC + "/*.fbx")):
    name = os.path.splitext(os.path.basename(f))[0]
    o = unreal.FbxImportUI()
    o.import_mesh, o.import_materials, o.import_textures, o.import_as_skeletal = True, False, False, False
    o.static_mesh_import_data.combine_meshes = True
    o.static_mesh_import_data.auto_generate_collision = False
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name, t.options = f, DST, name, o
    t.automated = t.replace_existing = t.save = True
    at.import_asset_tasks([t])
    sm = eal.load_asset(f"{DST}/{name}")
    for i, slot in enumerate(sm.get_editor_property("static_materials")):
        key = str(slot.get_editor_property("imported_material_slot_name")).split(".")[0].rstrip("_0123456789")
        sm.set_material(i, material(key))
    sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    eal.save_loaded_asset(sm)
    b = sm.get_bounding_box()
    unreal.log_warning(f"SAPIEN_CAMPPROP {name} size_cm={b.max.x-b.min.x:.0f},{b.max.y-b.min.y:.0f},{b.max.z-b.min.z:.0f} min_z={b.min.z:.0f}")
print("CAMPPROPS_OK")
