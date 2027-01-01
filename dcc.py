"""DCC integration. Keep the original object and create a new, unlinked comparison."""
import subprocess
import sys
import os
import json
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parent
APP=ROOT/'atlas_hollow.py'
ARGS=['--mode','fill'] if APP.stem=='atlas_gap_fill' else ['--ports','bottom']

def run_file(source,output,report,settings=None,python=None):
    """Run from Maya, Blender, a ZBrush companion script or a render farm."""
    python=python or os.environ.get('ATLAS_MESH_PYTHON')
    if not python:
        base=ROOT/'.venv'
        python=base/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if not Path(python).is_file():raise ValueError('Set ATLAS_MESH_PYTHON to your installed Atlas Python executable.')
    cmd=[str(python),'-IB',str(APP),str(source),'--output',str(output),'--report',str(report),'--json']
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONHOME','PYTHONPATH')}
    # DCC tools bundle native libraries which can shadow the external interpreter.
    if os.name!='nt':env.pop('LD_LIBRARY_PATH',None)
    proc=subprocess.run(cmd+list(ARGS if settings is None else settings),capture_output=True,env=env,timeout=1800)
    if proc.returncode!=0:raise RuntimeError((proc.stderr or proc.stdout).decode(errors='replace')[:1600])
    return json.loads(proc.stdout)

def write_obj(path,vertices,faces):
    with open(path,'x',encoding='ascii')as fp:
        for x,y,z in vertices:fp.write('v %.17g %.17g %.17g\n'%(x,y,z))
        for i,j,k in faces:fp.write('f %d %d %d\n'%(i+1,j+1,k+1))

def read_obj(path):
    v=[];f=[]
    for line in path.read_text(encoding='ascii').splitlines():
        a=line.split()
        if not a:continue
        if a[0]=='v':v.append(tuple(map(float,a[1:])))
        if a[0]=='f':f.append(tuple(int(x)-1 for x in a[1:]))
    return v,f

def process(vertices,triangles,settings=None,python=None):
    with TemporaryDirectory(prefix='atlas-mesh-')as tmp:
        p=Path(tmp)
        write_obj(p/'in.obj',vertices,triangles)
        receipt=run_file(p/'in.obj',p/'out.obj',p/'metrics.json',settings,python)
        v,f=read_obj(p/'out.obj')
    return v,f,receipt

def blender_selected(mm_per_unit=None,settings=None,python=None):
    """Use the active evaluated mesh in world space. Returns a separate Blender object."""
    import bpy
    source=bpy.context.active_object
    if not source or source.type!='MESH':raise ValueError('Select a mesh')
    units=bpy.context.scene.unit_settings
    if mm_per_unit is None:
        if units.system=='NONE':raise ValueError('Specify mm_per_unit explicitly for unitless scenes')
        mm_per_unit=1000*units.scale_length
    if not (mm_per_unit>0):raise ValueError('Invalid scale')
    obj=source.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=obj.to_mesh()
    try:
        mesh.calc_loop_triangles()
        points=[tuple((obj.matrix_world@v.co)*mm_per_unit) for v in mesh.vertices]
        rev=obj.matrix_world.to_3x3().determinant()<0
        triangles=[tuple(t.vertices)[::-1] if rev else tuple(t.vertices)for t in mesh.loop_triangles]
    finally:obj.to_mesh_clear()
    v,f,r=process(points,triangles,settings,python)
    result=bpy.data.meshes.new(source.name+' · Atlas Hollow')
    result.from_pydata([tuple(x/mm_per_unit for x in a)for a in v],[],f)
    result.update()
    new=bpy.data.objects.new(result.name,result)
    bpy.context.collection.objects.link(new)
    new['atlas_report']=json.dumps(r)
    return new

def maya_selected(settings=None,python=None):
    """Selected Maya mesh. MFnMesh coordinates use internal centimeters, independent of display units."""
    import maya.api.OpenMaya as om
    sel=om.MGlobal.getActiveSelectionList()
    if sel.length()!=1:raise ValueError('Select exactly one mesh')
    path=sel.getDagPath(0)
    if path.node().hasFn(om.MFn.kTransform):path.extendToShape()
    fn=om.MFnMesh(path)
    p=[(v.x*10,v.y*10,v.z*10)for v in fn.getPoints(om.MSpace.kWorld)]
    flat=list(fn.getTriangles()[1])
    f=[flat[i:i+3]for i in range(0,len(flat),3)]
    if path.inclusiveMatrix().det4x4()<0:f=[t[::-1]for t in f]
    v,out,r=process(p,f,settings,python)
    new=om.MFnMesh()
    new.create([om.MPoint(*(x/10 for x in a))for a in v],[3]*len(out),[i for t in out for i in t])
    return new.fullPathName(),r
