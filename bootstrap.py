"""One-click isolated setup. The first run needs the package index or a local wheelhouse."""
from pathlib import Path
import sys
import os
import subprocess
import venv

def main():
    root=Path(__file__).resolve().parent
    exe=root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    override=os.environ.get('ATLAS_MESH_PYTHON')
    if override:
        exe=Path(override)
    else:
        if not exe.is_file():
            print('Preparing Atlas Hollow in this folder…',flush=True)
            venv.EnvBuilder(with_pip=True).create(root/'.venv')
        if subprocess.call([str(exe),'-IB','-c','import numpy,scipy,trimesh,manifold3d,rtree']):
            subprocess.check_call([str(exe),'-IB','-m','pip','install','--only-binary=:all:','-r',str(root/'requirements.txt')])
    return subprocess.call([str(exe),'-IB',str(root/'atlas_hollow.py'),*(sys.argv[1:] or ['--ui'])])

if __name__=='__main__':raise SystemExit(main())
