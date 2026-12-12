"""Offline geometry interchange after direct edits to the supplied Blender file.
Run through scripts/render.sh. Does not resave or overwrite the edited scene.
"""
from pathlib import Path
import math, os, struct, bpy
root=Path(__file__).resolve().parents[1]
src=Path(os.environ.get("AUBE_SCENE",root/"build/H/La_voute_de_l_aube.blend")).resolve()
dest=Path(os.environ.get("AUBE_CACHE",root/"build/H")).resolve()
dest.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
sc=bpy.context.scene
cam=sc.camera
pivot=bpy.data.objects['Clé · pivot']
sc.frame_set(145)
deps=bpy.context.evaluated_depsgraph_get()
with (dest/'decor.bin').open('wb') as f:
    for collection in sc.collection.children:
        if not collection.name.startswith(('I ·','II ·','III ·','IV ·')): continue
        for ob in collection.all_objects:
            if ob.type!='MESH' or ob.hide_render: continue
            obj=ob.evaluated_get(deps)
            mesh=obj.to_mesh()
            moving=ob.parent==pivot
            mat=obj.matrix_world
            if moving: mat=pivot.matrix_world.inverted() @ mat
            mesh.calc_loop_triangles()
            points=[tuple(mat @ v.co) for v in mesh.vertices]
            for t in mesh.loop_triangles:
                p,q,r=[points[i] for i in t.vertices]
                f.write(struct.pack('<9fii',*p,*q,*r,t.material_index,int(moving)))
            obj.to_mesh_clear()
with (dest/'mouvement.bin').open('wb') as f:
    for i in range(255*4+1):
        sc.frame_set(1+i//4,subframe=(i%4)/4.)
        C=cam.matrix_world
        R=C.to_3x3().normalized()
        T=pivot.matrix_world
        M=T.to_3x3().normalized()
        f.write(struct.pack('<26f',*C.translation,*R.col[0],*R.col[1],*(-R.col[2]),
            cam.data.lens,cam.data.shift_y,*T.translation,*M.col[0],*M.col[1],*M.col[2]))
print('Geometry and 120 Hz camera / pivot samples saved:',dest)
