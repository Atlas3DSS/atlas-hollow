"""Geometry-only transport. Read through memory, never follow sidecar paths."""
import io
import os
import hashlib
import struct
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import math
import numpy as np
import trimesh
import manifold3d as mf

M=mf.Manifold
LIMIT=256*1024*1024
FORMATS=('stl','obj','npz','3mf','ply')

class Hold(Exception):
    """Input is readable but needs independent review or another preparation step."""

def require(ok,msg):
    if not ok: raise Hold(msg)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def arrays(v,f):
    v=np.asarray(v)
    f=np.asarray(f)
    require(v.ndim==2 and v.shape[1]==3 and v.dtype.kind in 'fiu' and np.isfinite(v).all(),'Invalid XYZ coordinates')
    require(f.ndim==2 and f.shape[1]==3 and f.dtype.kind in 'iu' and len(f)>0,'Expected triangular faces')
    require(len(f)<=5_000_000 and len(v)<=15_000_000 and f.min()>=0 and f.max()<len(v),'Invalid or oversized triangle table')
    require(np.max(abs(v))<1.e7,'Coordinates outside supported millimeter range')
    return np.ascontiguousarray(v,dtype='f8'),np.ascontiguousarray(f,dtype='u4')

def zipper(data):
    z=zipfile.ZipFile(io.BytesIO(data))
    require(len(z.infolist())<500 and sum(i.file_size for i in z.infolist())<=LIMIT*3,'Archive limit')
    require(len(z.namelist())==len(set(z.namelist())),'Ambiguous archive names')
    return z

def three(data):
    with zipper(data)as z:
        paths=[a for a in z.namelist() if a.lower().endswith('.model')]
        require(len(paths)==1,'Use a single 3MF model or export STL')
        raw=z.read(paths[0])
    require(b'<!' not in raw,'Unsupported XML entity or comment')
    model=ET.fromstring(raw)
    require(model.get('unit','millimeter')=='millimeter','3MF units must be millimeters')
    blocks={}
    for obj in model.findall('./{*}resources/{*}object'):
        mesh=obj.find('./{*}mesh')
        require(mesh is not None and obj.get('id') not in blocks,'Export 3MF assemblies as a flat mesh')
        blocks[obj.get('id')]=arrays([[float(p.get(k))for k in 'xyz']for p in mesh.findall('./{*}vertices/{*}vertex')],
                                     [[int(p.get(k))for k in ('v1','v2','v3')]for p in mesh.findall('./{*}triangles/{*}triangle')])
    items=[]
    for item in model.findall('./{*}build/{*}item'):
        require(item.get('objectid') in blocks,'Unknown 3MF object')
        v,f=blocks[item.get('objectid')]
        if item.get('transform'):
            t=np.array([float(i)for i in item.get('transform').split()]).reshape((4,3))
            if np.linalg.det(t[:3])<0:f=f[:,::-1]
            v=v@t[:3]+t[3]
        items.append((v,f))
    return join(items)

def join(items):
    require(len(items)>0,'No meshes')
    parts=[];inds=[];n=0
    for v,f in items:
        parts.append(v);inds.append(f+n);n+=len(v)
    return arrays(np.vstack(parts),np.vstack(inds))

def read(data,fmt):
    require(0<len(data)<=LIMIT,'Empty file or file over 256 MiB')
    require(fmt in FORMATS,'Use STL, triangle OBJ, PLY, 3MF or indexed NPZ')
    if fmt=='npz':
        with zipper(data)as z:
            require(set(z.namelist())=={'vertices.npy','faces.npy'},'NPZ needs vertices and faces')
        with np.load(io.BytesIO(data),allow_pickle=False)as z:
            return arrays(z['vertices'],z['faces'])
    if fmt=='3mf':return three(data)
    if fmt=='obj':
        v=[];f=[]
        for row in data.decode('utf-8-sig').splitlines():
            cols=row.split('#')[0].split()
            if not cols:continue
            if cols[0]=='v':v.append([float(x)for x in cols[1:4]])
            if cols[0]=='f':
                require(len(cols)>=4,'Invalid OBJ face')
                idx=[int(x.split('/')[0])for x in cols[1:]]
                require(all(x!=0 for x in idx),'OBJ indices start at one')
                idx=[x-1 if x>0 else len(v)+x for x in idx]
                require(len(idx)==3,'Triangulate OBJ polygons before export')
                f.append(idx)
        return arrays(v,f)
    if fmt=='stl' and len(data)>=84 and len(data)==84+50*struct.unpack_from('<I',data,80)[0]:
        tri=np.frombuffer(data,dtype=[('n','<f4',3),('p','<f4',(3,3)),('attr','<u2')],offset=84)['p']
        v,f=np.unique(tri.reshape((-1,3)),axis=0,return_inverse=True)
        return arrays(v,f.reshape((-1,3)))
    if fmt=='ply':
        require(b'texturefile' not in data[:65536].lower(),'Export PLY without external textures')
    t=trimesh.load_mesh(io.BytesIO(data),file_type=fmt,process=False,allow_remote=False)
    if fmt=='stl':
        v,f=np.unique(t.vertices[t.faces].reshape(-1,3),axis=0,return_inverse=True)
        return arrays(v,f.reshape(-1,3))
    return arrays(t.vertices,t.faces)

def checked(m):
    require(m.status()==mf.Error.NoError and not m.is_empty(),'Expected a nonempty closed, consistently oriented manifold')
    return m

def solid(v,f):
    return checked(M(mf.Mesh64(np.array(v,dtype='f8',copy=True,order='C'),np.array(f,dtype='u8',copy=True,order='C'))))

def unpack(m):
    t=checked(m).to_mesh64()
    return arrays(t.vert_properties[:,:3],t.tri_verts)

def split(v,f):
    # Negative shells must retain their sign. Default trimesh processing
    # can inadvertently reverse a cavity, so decompose through Manifold.
    parts=solid(v,f).decompose()
    positive=[t for t in parts if t.volume()>0]
    negative=[t for t in parts if t.volume()<0]
    require(positive and len(positive)+len(negative)==len(parts),'Invalid zero-volume or reversed mesh')
    require(len(parts)<=2048,'Too many parts for one operation')
    for a in negative:
        require(any((inverted(a)-p).is_empty() for p in positive),'Uncontained inverted component')
    return positive,negative

def inverted(m):
    v,f=unpack(m)
    return solid(v,f[:,::-1])

def union(items):
    require(items,'Empty operation')
    return checked(items[0] if len(items)==1 else M.batch_boolean(items,mf.OpType.Add))

def stats(v,f):
    return dict(vertices=len(v),faces=len(f),bounds_mm=[v.min(0).tolist(),v.max(0).tolist()],
        signed_mm3=float(trimesh.Trimesh(v,f,process=False).volume))

def emit(v,f,fmt):
    require(fmt in FORMATS,'Unknown output format')
    if fmt=='npz':
        b=io.BytesIO();np.savez(b,vertices=v,faces=f);return b.getvalue()
    if fmt=='obj':
        b=io.StringIO()
        np.savetxt(b,v,'v %.17g %.17g %.17g')
        np.savetxt(b,f.astype('i8')+1,'f %d %d %d')
        return b.getvalue().encode()
    if fmt=='3mf':
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED)as z:
            def put(n,content):
                meta=zipfile.ZipInfo(n);meta.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(meta,content)
            put('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
            put('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="r1" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
            b=io.StringIO()
            b.write('<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><resources><object id="1" type="model"><mesh><vertices>')
            np.savetxt(b,v,'<vertex x="%.17g" y="%.17g" z="%.17g"/>')
            b.write('</vertices><triangles>')
            np.savetxt(b,f,'<triangle v1="%d" v2="%d" v3="%d"/>')
            b.write('</triangles></mesh></object></resources><build><item objectid="1"/></build></model>')
            put('3D/3dmodel.model',b.getvalue())
        return out.getvalue()
    return trimesh.Trimesh(v,f,process=False).export(file_type=fmt)

def save(path,data):
    with Path(path).open('xb')as f:f.write(data)
