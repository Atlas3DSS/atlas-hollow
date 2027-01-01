"""Run using blender --background --factory-startup --python-exit-code 1 --python blender_smoke.py."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bpy
from dcc import blender_selected
source=bpy.context.active_object
source.scale=(10.,10.,10.)
source.location=(2.,-3.,8.)
bpy.context.view_layer.update()
before=source.matrix_world.copy()
n=len(bpy.data.objects)
candidate=blender_selected(mm_per_unit=1)
assert candidate!=source and source.matrix_world==before and candidate['atlas_report']
assert len(bpy.data.objects)==n+1 and len(candidate.data.polygons)>0
print('BLENDER_BRIDGE_OK',candidate.name,len(candidate.data.polygons))
