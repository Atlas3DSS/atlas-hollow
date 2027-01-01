"""Procedural geometry, CLI, and local frontend integration."""
import sys, io, json, threading, tempfile, subprocess, urllib.request, unittest
from pathlib import Path
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P))
import numpy as np
import atlas_mesh as am
from atlas_mesh import M,Hold,unpack
import engine as e
import studio

gap=e.SLUG=='atlas-gap-fill'
ENTRY=P/(e.SLUG.replace('-','_')+'.py')
action=dict(mode='fill') if gap else dict(ports='bottom')
class Review(unittest.TestCase):
    def test_demo(self):
        m,overlay,r=e.run(*e.demo(),action)
        self.assertEqual(r['status'],'applied')
        self.assertGreater(len(overlay[1]),0)
        if gap:
            self.assertAlmostEqual(r['added_mm3'],4096)
            self.assertEqual(r['sealed_after'],0)
        else:
            self.assertGreater(r['removed_mm3'],0)
            self.assertEqual(len(r['openings']),1)
            self.assertEqual(len(am.solid(*m).decompose()),1)

    def test_roundtrip(self):
        mesh=unpack(M.cube((15,14,16),True))
        for fmt in am.FORMATS:
            with self.subTest(fmt=fmt):
                data=am.emit(*mesh,fmt)
                x=am.read(data,fmt)
                self.assertEqual(len(x[1]),12)
                self.assertAlmostEqual(am.solid(*x).volume(),15*14*16,places=3)
                if fmt=='npz':self.assertTrue(np.array_equal(x[0],mesh[0]))

    def test_open_rejected(self):
        v,f=unpack(M.cube((14,14,14)))
        with self.assertRaises(Hold):e.run(v,f[1:],{})

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'source.stl'
            data=am.emit(*e.demo(),'stl')
            path.write_bytes(data)
            self.assertEqual(studio.main([str(path),'-o',str(path),'--quiet']),1)
            self.assertEqual(path.read_bytes(),data)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'result.obj'
            r=Path(tmp)/'receipt.json'
            flag=['--mode','fill'] if gap else ['--ports','bottom']
            proc=subprocess.run([sys.executable,'-IB',str(ENTRY),'--demo','-o',str(path),'--report',str(r),'--json',*flag],capture_output=True)
            self.assertEqual(proc.returncode,0,(proc.stdout,proc.stderr))
            self.assertEqual(json.loads(proc.stdout)['output_sha256'],am.sha(path.read_bytes()))
            self.assertEqual(r.read_bytes(),proc.stdout.replace(b'\r\n',b'\n'))

    def test_ui(self):
        srv,url=studio.server()
        th=threading.Thread(target=srv.serve_forever);th.start()
        try:
            with urllib.request.urlopen(url,timeout=10) as response:self.assertIn(e.TITLE.encode(),response.read())
            req=urllib.request.Request(url+'process',data=b'',headers={'X-Format':'demo','X-Settings':json.dumps(action)})
            with urllib.request.urlopen(req,timeout=40) as response:
                x=json.loads(response.read())
            self.assertEqual(x['report']['status'],'applied')
            self.assertTrue(x['source'] and x['overlay'] and x['output'])
            with self.assertRaises(urllib.error.HTTPError) as err:
                urllib.request.urlopen(urllib.request.Request(url+'process',data=b'',headers={'Origin':'https://invalid.example'}))
            err.exception.close()
            self.assertEqual(err.exception.code,403)
        finally:srv.shutdown();srv.server_close();th.join()

    @unittest.skipUnless(gap,'Only gap tool')
    def test_no_false_fill(self):
        mesh=unpack(M.cube((15,16,17)))
        m,mark,r=e.run(*mesh,action)
        self.assertEqual(r['status'],'clean')
        self.assertIsNone(mark)
        self.assertTrue(np.array_equal(mesh[1],m[1]))

    @unittest.skipUnless(gap,'Only gap tool')
    def test_append(self):
        parent=M.cube((20,20,20),True)-M.cube((8,8,8),True)
        v,f=unpack(parent)
        (w,g),patch,r=e.run(v,f,dict(mode='append'))
        self.assertTrue(r['prefix_preserved'])
        self.assertEqual(w[:len(v)].tobytes(),v.tobytes())
        self.assertEqual(g[:len(f)].tobytes(),f.tobytes())
        self.assertGreater(am.solid(*patch).volume(),8**3)

    @unittest.skipUnless(gap,'Only gap tool')
    def test_virtual_lid(self):
        obj=M.cube((20,20,20),True)-M.cube((4,4,4),True)
        for width in (.04,.4):
            v,f=unpack(obj-M.cube((width,width,12),True).translate((0,0,6)))
            opts=dict(box=[-3,-3,-3,3,3,3],mode='fill')
            self.assertIsNone(e.run(v,f,opts)[0])
            opts['accidental']=True
            self.assertEqual(e.run(v,f,opts)[0] is not None,width<.25)

    @unittest.skipUnless(gap,'Only gap tool')
    def test_scout_and_npz_precision(self):
        outer=M.cube((20,20,20),True)
        inner=M.cube((8,8,8),True)
        v,f=unpack(outer-inner)
        x=am.emit(v.astype('f4'),f,'npz')
        r,out,*_=studio.run_bytes(x,'npz',dict(mode='append',scan=.5),'npz')
        self.assertEqual(r['scout']['total'],1)
        with np.load(io.BytesIO(out),allow_pickle=False)as z:
            self.assertEqual(z['vertices'][:len(v)].tobytes(),v.astype('f4').tobytes())
            self.assertEqual(z['faces'][:len(f)].tobytes(),f.tobytes())

    @unittest.skipIf(gap,'Only hollow tool')
    def test_existing_void_and_step(self):
        a=M.cube((20,20,20),True)-M.cube((4,4,4),True)
        with self.assertRaises(Hold):e.run(*unpack(a),{})
        r=e.run(*unpack(M.cube((13,20,14))),{'ports':'bottom','wall':1.85,'neck':2.5})[2]
        self.assertGreaterEqual(r['minimum_cell_mm'],2.5)

    @unittest.skipIf(gap,'Only hollow tool')
    def test_minima(self):
        for w,d in ((1.849,5),(2,2.499),(float('inf'),3)):
            with self.assertRaises(Hold):e.validate(w,d)
        e.validate(1.85,2.5)
        with self.assertRaises(Hold):e.run(*unpack(M.cube((20,4,17))),action)

    @unittest.skipIf(gap,'Only hollow tool')
    def test_drain_and_conservation(self):
        model=M.cube((20,20,20))
        out,core,r=e.run(*unpack(model),{})
        self.assertIsNone(out)
        self.assertEqual(r['status'],'preview')
        lo,hi=np.array(am.solid(*core).bounding_box()).reshape(2,3)
        self.assertTrue((lo>=2).all() and (hi<=18).all())
        self.assertLess(r['work']['blocks'],r['work']['cell_count'])
        self.assertEqual(r['work']['rays'],1)
        result,_,info=e.run(*unpack(model),dict(ports='both'))
        self.assertEqual(len(info['openings']),2)
        self.assertTrue((am.solid(*result)-model).is_empty())

    @unittest.skipIf(gap,'Only hollow tool')
    def test_joint(self):
        x=np.zeros((3,1,3),bool);x[0,:,:]=True;x[2,:,:]=True;x[1,0,2]=True
        reach=e.reachable(x,[0,0,0])
        self.assertFalse(reach[2,0,0])
        self.assertTrue(reach[2,0,2])

if __name__=='__main__':unittest.main(verbosity=2)
