"""Run with Blender: blender -b --factory-startup --python-exit-code 1 -P scripts/preflight.py"""
import bpy
import numpy as np
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
if bpy.app.version < (4,2,0): raise RuntimeError('Blender 4.2+ required')
import sdf, mesh, sheet, fit, shade, optimize
print('PASS: Blender', bpy.app.version_string, 'NumPy',np.__version__)
for engine in ('BLENDER_WORKBENCH',):
    if engine not in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items.keys(): raise RuntimeError('Missing '+engine)
for operator in ('gltf','fbx'):
    try: getattr(bpy.ops.export_scene,operator).get_rna_type()
    except Exception: print('WARNING: exporter unavailable:',operator)
print('Preflight complete. Run sample to verify rendering and export.')
