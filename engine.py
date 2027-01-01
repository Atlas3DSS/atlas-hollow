"""Conservative room and neck construction for closed solids in millimeters."""
import numpy as np
import math
from collections import deque
from atlas_mesh import M, checked, split, union, unpack, solid, require, Hold, mf
from rtree import index

TITLE='Atlas Hollow'
SLUG='atlas-hollow'
TAG='Hollowing'
def demo():
    return unpack(checked(M.cube((28,22,24),True)+M.sphere(13,40).translate((0,0,9))))

def validate(wall,neck):
    require(np.isfinite([wall,neck]).all() and wall>=1.85 and neck>=2.5,
            'Minimum wall is 1.85 mm and minimum clear neck is 2.50 mm')

def overlaps(tri,lo,hi):
    """Inclusive separating-axis test. An uncertain cell stays solid."""
    if not len(tri):return False
    t=tri-(lo+hi)*.5
    half=(hi-lo)*.5
    edges=np.roll(t,-1,axis=1)-t
    def reject(axis):
        z=np.einsum('nij,nj->ni',t,axis)
        r=abs(axis)@half+1.e-9*(1+np.linalg.norm(axis,axis=1))
        return (np.min(z,1)>r)|(np.max(z,1)<-r)
    bad=reject(np.cross(edges[:,0],edges[:,1]))
    if bad.all():return False
    for j in range(3):
        for d in np.eye(3):
            bad|=reject(np.cross(edges[:,j],d))
            if bad.all():return False
    return True

def lattice(m,wall,neck,cap=150000):
    """Certify an entire block of wall-expanded cells with one spatial test."""
    lo,hi=np.array(m.bounding_box()).reshape(2,3)
    # Circumscribed 48-gon gives a drain whose inscribed disk meets the width.
    min_width=neck/math.cos(math.pi/48)+.004
    margin=wall+.001
    dim=np.floor((hi-lo-2*margin)/min_width).astype(int)
    require((dim>0).all(),'No room for this wall and neck. Keep the part solid or lower preferences within bounds.')
    require(math.prod(map(int,dim))<=cap,'Cell budget exceeded. Increase neck size or split the model.')
    step=(hi-lo-2*margin)/dim
    start=lo+margin
    v,f=unpack(m)
    t=v[f]
    boxes=np.hstack([t.min(1),t.max(1)])
    prop=index.Property();prop.dimension=3
    tree=index.Index(((i,b,None)for i,b in enumerate(boxes)),properties=prop)
    mask=np.zeros(tuple(dim),bool)
    counters={'cell_count':mask.size,'blocks':0,'surface_candidates':0,'rays':0}
    def descend(a,b):
        counters['blocks']+=1
        l=start+step*a-wall
        h=start+step*b+wall
        idx=np.fromiter(tree.intersection(tuple(np.r_[l,h])),dtype=np.int64)
        counters['surface_candidates']+=len(idx)
        if len(idx):
            if len(idx)>512 and np.any(b-a>1):
                touch=True
            else:touch=overlaps(t[idx],l,h)
        else:touch=False
        if not touch:
            counters['rays']+=1
            p=(l+h)/2
            # No surface crosses the expanded connected box. The interior
            # classification at one point then applies to the whole box.
            ray=m.ray_cast(tuple(p),tuple(hi+(hi-lo+1)*[1.017,1.247,1.961]))
            if len(ray)%2 and np.dot(ray[0].normal,hi+(hi-lo+1)*[1.017,1.247,1.961]-p)>0:
                mask[tuple(slice(x,y) for x,y in zip(a,b))]=True
            return
        k=int(np.argmax(b-a))
        if b[k]-a[k]<2:return
        low=b.copy();high=a.copy()
        low[k]=high[k]=(a[k]+b[k])//2
        descend(a,low);descend(high,b)
    descend(np.zeros(3,int),dim)
    tree.close()
    require(mask.any(),'No certified core. Narrow or uncertain features remain solid.')
    return mask,start,step,counters

def reachable(mask,seed):
    out=np.zeros_like(mask)
    todo=deque([tuple(seed)])
    out[tuple(seed)]=True
    while todo:
        a=todo.popleft()
        for axis,d in ((0,-1),(0,1),(1,-1),(1,1),(2,1)):
            b=list(a);b[axis]+=d
            if 0<=b[axis]<mask.shape[axis] and mask[tuple(b)] and not out[tuple(b)]:
                out[tuple(b)]=True
                todo.append(tuple(b))
    return out

def room(mask,start,step):
    # Equal lattice faces merge. Each path admits a disk of the specified
    # size, including at a bend where adjacent boxes share an entire face.
    cells=mask.copy()
    blocks=[]
    for a in np.argwhere(mask):
        if not cells[tuple(a)]:continue
        b=a+1
        for k in range(3):
            while b[k]<mask.shape[k]:
                s=[slice(x,y) for x,y in zip(a,b)]
                s[k]=b[k]
                if not cells[tuple(s)].all():break
                b[k]+=1
        cells[tuple(slice(x,y)for x,y in zip(a,b))]=False
        p=start+step*a;q=start+step*b
        blocks.append(M.cube(tuple(q-p)).translate(tuple(p)))
    require(len(blocks)<=4096,'Too many blocks. Split the model or increase neck size.')
    core=union(blocks)
    require(len(core.decompose())==1,'Disconnected interior. Review before drilling.')
    require(math.isclose(core.volume(),float(mask.sum()*np.prod(step)),rel_tol=1.e-7),'Core connectivity mismatch')
    return core,len(blocks)

def run(v,f,opts):
    wall=float(opts.get('wall',2));neck=float(opts.get('neck',5))
    validate(wall,neck)
    mode=opts.get('ports','preview')
    require(mode in ('preview','bottom','both'),'Unknown outlet choice')
    pos,neg=split(v,f)
    require(not neg,'Existing internal surfaces. Review cavities before hollowing.')
    obj=union(pos)
    require(len(obj.decompose())==1,'Use a single solid without existing voids')
    mask,start,step,obs=lattice(obj,wall,neck)
    dims=np.array(mask.shape)
    low=np.argwhere(mask)
    seeds=sorted(low,key=lambda x:(x[2],np.linalg.norm(x[:2]+.5-dims[:2]*.5)))
    seed=seeds[0]
    keep=reachable(mask,seed)
    core,count=room(keep,start,step)
    require(checked(core).volume()>0 and (core-obj).is_empty(),'Core containment failed')
    lo,hi=np.array(obj.bounding_box()).reshape(2,3)
    r=neck/(2*math.cos(math.pi/48))
    info={'wall_mm':wall,'neck_mm':neck,'minimum_cell_mm':float(step.min()),
          'eligible_cells':int(mask.sum()),'connected_cells':int(keep.sum()),'blocks':count,'work':obs,
          'ports':mode,'core_mm3':core.volume(),'openings':[],
          'wall_scope':'Wall clearance applies to the internal core. Explicit ports are excluded.',
          'notice':'Gravity path on the selected lattice only. Check cups, venting, orientation, local stress and slicing before use.'}
    tool=core
    positions=[('bottom',seed)]
    if mode=='both':
        points=np.argwhere(keep)
        positions.append(('top',max(points,key=lambda x:(x[2],np.linalg.norm(seed[:2]-x[:2])))))
    for side,k in positions:
        p=start+(k+.5)*step
        end=p.copy()
        end[2]=(lo[2]-1 if side=='bottom' else hi[2]+1)
        hits=obj.ray_cast(tuple(p),tuple(end))
        require(len(hits)==1,'An outlet would cross additional surfaces. Reorient or split the part.')
        info['openings'].append(dict(side=side,xyz_mm=list(map(float,hits[0].position)),clear_diameter_mm=neck))
        z0=min(p[2],end[2])
        cutter=M.cylinder(abs(p[2]-end[2]),r,r,48).translate((p[0],p[1],z0))
        removed=checked(cutter^obj)
        require(len(removed.decompose())==1,'Port would cut another region')
        tool=checked(tool+cutter)
    if mode=='preview':
        info.update(status='preview',notice='Preview only. Confirm proposed outlet positions. A sealed hollow is never exported.')
        return None,unpack(core),info
    result=checked(obj-tool)
    require(len(result.decompose())==1,'Result has a sealed surface or disconnected piece')
    require(result.volume()<obj.volume(),'No material removed')
    info.update(status='applied',removed_mm3=obj.volume()-result.volume(),removal_percent=100*(1-result.volume()/obj.volume()))
    return unpack(result),unpack(core),info
