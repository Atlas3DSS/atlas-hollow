"""Shared local frontend protocol. This installation has no dependency on another tool."""
import argparse, sys, os, io, json, base64, hashlib, math, threading, secrets, webbrowser, struct
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np
import atlas_mesh as am
import engine as engine
from atlas_mesh import Hold, require, FORMATS, sha

FIELDS={'atlas-gap-fill':{'mode','ids','scan','box','accidental','overlap','pixel_x','pixel_y'},
        'atlas-hollow':{'wall','neck','ports'}}

def prepare(path=None,data=None,fmt=None):
    if path is not None:
        require(path.stat().st_size<=am.LIMIT,'File too large')
        data=path.read_bytes();fmt=path.suffix[1:].lower()
    if data is None:
        v,f=engine.demo()
        data=am.emit(v,f,'npz')
        fmt='npz'
    return data,fmt,am.read(data,fmt)

def run_bytes(data,fmt,params,output='stl'):
    require(type(params) is dict and not set(params)-FIELDS[engine.SLUG],'Unknown settings')
    if 'accidental' in params:require(type(params['accidental']) is bool,'Expected boolean confirmation')
    require(not any(type(v)is bool for k,v in params.items()if k!='accidental'),'Numeric settings cannot be boolean')
    v,f=am.read(data,fmt)
    result,overlay,details=engine.run(v,f,params)
    report=dict(tool=engine.SLUG,schema=1,before=am.stats(v,f),input_sha256=sha(data),
                input_format=fmt,settings=params,approved_for_print=False,**details)
    payload=None
    if result is not None:
        if report.get('prefix_preserved') and output==fmt=='npz':
            with np.load(io.BytesIO(data),allow_pickle=False) as z:
                v0,f0=z['vertices'],z['faces']
            require(v0.dtype in (np.dtype('f4'),np.dtype('f8')) and f0.dtype in (np.dtype('u4'),np.dtype('i4'),np.dtype('u8'),np.dtype('i8')),
                    'Index-preserving NPZ requires float32/64 and 32/64-bit index arrays')
            result=(result[0].astype(v0.dtype),result[1].astype(f0.dtype))
            require(result[0][:len(v)].tobytes()==v0.tobytes() and result[1][:len(f)].tobytes()==f0.tobytes(),'Input arrays changed')
        payload=am.emit(*result,output)
        reloaded=am.read(payload,output)
        before,after=am.stats(*result),am.stats(*reloaded)
        require(before['faces']==after['faces'] and np.allclose(before['bounds_mm'],after['bounds_mm'],atol=1.e-4,rtol=1.e-6),'Output verification failed')
        if report.get('prefix_preserved') and output=='npz':
            require(reloaded[0][:len(v)].tobytes()==v.tobytes() and reloaded[1][:len(f)].tobytes()==f.tobytes(),'Changed indexed output')
        if not report.get('prefix_preserved') and report['status']=='applied':
            check=am.solid(*reloaded)
            require(all(p.volume()>0 for p in check.decompose()) or report.get('sealed_after',0)>0,'Serialization left a trapped shell')
        report.update(after=after,output_sha256=sha(payload),output_format=output)
    return report,payload,(v,f),overlay,result

def output_json(obj):
    return json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':')).encode()

def drawing(mesh):
    if mesh is None:return ''
    v,f=mesh
    # Visualization is sampled only for large files. Processing uses all faces.
    step=max(1,(len(f)+249999)//250000)
    return base64.b64encode(v[f[::step]].astype('<f4').tobytes()).decode('ascii')

def server():
    token=secrets.token_urlsafe(24)
    lock=threading.Lock()
    prefix='/'+token+'/'
    template=Path(__file__).with_name('studio.html').read_text(encoding='utf-8')
    body=template.replace('__TOOL__',engine.SLUG).replace('__TITLE__',engine.TITLE).encode()
    class Web(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def valid(self):
            host='127.0.0.1:'+str(self.server.server_address[1])
            return self.headers.get('Host')==host and self.headers.get('Origin','http://'+host)=='http://'+host
        def reply(self,code,data,mime='application/json'):
            self.send_response(code)
            self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            if self.path!=prefix or not self.valid():return self.reply(404,b'{}')
            self.reply(200,body,'text/html; charset=utf-8')
        def do_POST(self):
            if self.path!=prefix+'process' or not self.valid():return self.reply(403,b'{}')
            if not lock.acquire(False):return self.reply(429,b'{"error":"Another operation is active"}')
            try:
                n=int(self.headers.get('Content-Length','-1'))
                require(0<=n<=am.LIMIT,'File size limit')
                params=json.loads(self.headers.get('X-Settings','{}'))
                fmt=self.headers.get('X-Format','')
                dest=self.headers.get('X-Export','stl')
                require(dest in FORMATS,'Output format')
                data=self.rfile.read(n)
                if fmt=='demo':
                    data=am.emit(*engine.demo(),'npz');fmt='npz'
                r,out,src,mark,done=run_bytes(data,fmt,params,dest)
                self.reply(200,output_json(dict(report=r,source=drawing(src),overlay=drawing(mark),after=drawing(done),
                                               output=base64.b64encode(out).decode('ascii')if out else '')))
            except Exception as e:
                self.reply(422,output_json(dict(error=str(e)[:240] or 'Unable to read this model')))
            finally:lock.release()
    srv=ThreadingHTTPServer(('127.0.0.1',0),Web)
    return srv,'http://127.0.0.1:'+str(srv.server_address[1])+prefix

def main(argv=None):
    p=argparse.ArgumentParser(prog=engine.SLUG,description=engine.TITLE+' · offline geometry in mm')
    p.add_argument('input',type=Path,nargs='?')
    p.add_argument('-o','--output',type=Path)
    p.add_argument('--report',type=Path)
    p.add_argument('--json',action='store_true')
    p.add_argument('--quiet',action='store_true')
    p.add_argument('--demo',action='store_true')
    p.add_argument('--ui',action='store_true')
    p.add_argument('--no-browser',action='store_true')
    if engine.SLUG=='atlas-gap-fill':
        p.add_argument('--mode',choices=['inspect','fill','append'],default='inspect')
        p.add_argument('--scan',type=float,help='Optional grid pitch (mm) to suggest narrow regions')
        p.add_argument('--ids',nargs='+',type=int)
        p.add_argument('--box',nargs=6,type=float)
        p.add_argument('--accidental',action='store_true')
        p.add_argument('--pixel-x',type=float,default=50)
        p.add_argument('--pixel-y',type=float,default=50)
        p.add_argument('--overlap',type=float,default=.025)
    else:
        p.add_argument('--wall',type=float,default=2)
        p.add_argument('--neck',type=float,default=5)
        p.add_argument('--ports',choices=['preview','bottom','both'],default='preview')
    a=p.parse_args(argv)
    if a.ui or not (sys.argv[1:] if argv is None else argv):
        srv,url=server()
        print(url,flush=True)
        if not a.no_browser:webbrowser.open(url)
        try:srv.serve_forever()
        except KeyboardInterrupt:pass
        finally:srv.server_close()
        return 0
    try:
        if bool(a.input)==a.demo:raise ValueError('Supply one input or --demo')
        paths=[v.resolve()for v in (a.input,a.output,a.report)if v]
        if len(set(paths))!=len(paths):raise ValueError('Input, output and report must be distinct')
        for path in (a.output,a.report):
            if path and (path.exists() or path.is_symlink()):raise ValueError('Refusing to overwrite '+path.name)
        settings={k:v for k,v in vars(a).items()if k in FIELDS[engine.SLUG]and v is not None}
        data,fmt,_=prepare(a.input)
        outfmt=a.output.suffix.lower()[1:] if a.output else 'stl'
        result,out,*_=run_bytes(data,fmt,settings,outfmt)
        code=0 if result['status']in('applied','clean') else 2
        if out is not None and a.output:am.save(a.output,out)
    except Exception as e:
        code=2 if isinstance(e,Hold)else 1
        result=dict(status='hold' if code==2 else 'error',error=str(e),tool=engine.SLUG)
    try:
        line=output_json(result)
        if a.report and a.report!=a.input and not a.report.exists() and not a.report.is_symlink() and a.report!=a.output:
            am.save(a.report,line+b'\n')
        if a.json or not a.quiet:print(line.decode())
    except Exception as e:
        if not a.quiet:print(str(e),file=sys.stderr)
        return 1
    return code
