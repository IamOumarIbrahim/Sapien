import bpy
bpy.ops.wm.open_mainfile(filepath="/home/oumar/Sapien/ReviewAssets/Humans/Tribes/Temperate_Man_A/Temperate_Man_A.blend")
for o in bpy.data.objects:
    print("OBJ",o.name,o.type,o.hide_render,len(o.data.vertices) if o.type=='MESH' else '', [m.name for m in o.data.materials] if o.type=='MESH' else '')
    if o.type=='ARMATURE':
        for b in o.data.bones:
            if b.name.endswith('_r') or not b.name.endswith('_l'): print("B",b.name,b.parent.name if b.parent else None,[round(x,3) for b_ in [b.head_local] for x in b_])
for m in bpy.data.materials:
    if m.use_nodes: print("MAT",m.name,[n.image.filepath for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image])
