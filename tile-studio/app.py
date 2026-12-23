"""Local-only editor for tile detection and classification datasets."""
from urllib.parse import unquote
import hashlib
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import sys
import threading
import time
import webbrowser
from collections import Counter
import cv2
import numpy as np
from vision import STATIC, LABELS, ZONES, propose, read_image, upright

ROOT=STATIC.parent
DATA=ROOT/'data'
OUT=ROOT/'exports'
LOCK=threading.Lock()


def encode(im):
    success,encoded=cv2.imencode('.png',im)
    if not success: raise ValueError('画像を保存できません。')
    return encoded.tobytes()


def save(rec):
    key=rec['id']
    tmp=DATA/(key+'.tmp')
    tmp.write_text(json.dumps(rec,ensure_ascii=False,indent=2),encoding='utf8')
    os.replace(tmp,DATA/(key+'.json'))


def load(key):
    if not re.fullmatch('[0-9a-f]{64}',key): raise ValueError('不正な画像IDです。')
    return json.loads((DATA/(key+'.json')).read_text(encoding='utf8'))


def records():
    return sorted([load(p.stem) for p in DATA.glob('*.json')],key=lambda a:a['created'])


def summary():
    out=[]
    counts=Counter()
    for rec in records():
        good=[b['tile'] for b in rec['boxes'] if b['ok']]
        if rec['ready']: counts.update(good)
        out.append(dict(id=rec['id'],group=rec['group'],ready=rec['ready'],total=len(rec['boxes']),done=len(good)))
    return dict(items=out,counts=counts,tiles=LABELS,zones=ZONES)


def group_name(s):
    if not isinstance(s,str) or not 1<=len(s.strip())<=60: raise ValueError('牌譜名を1〜60文字で指定してください。')
    return s.strip()


def ingest(raw,group):
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    if im is None: raise ValueError('画像を開けません。')
    h,w=im.shape[:2]
    if min(h,w)<64 or w*h>25000000: raise ValueError('画像サイズを確認してください。')
    key=hashlib.sha256(f'{w}x{h}'.encode()+im.tobytes()).hexdigest()
    if np.array_equal(im,read_image(STATIC/'demo.png')):
        return dict(id='demo',duplicate=False)
    if (DATA/(key+'.json')).exists(): return dict(id=key,duplicate=True)
    rec=dict(id=key,created=time.time_ns(),w=w,h=h,group=group_name(group),ready=False,boxes=propose(im))
    (DATA/(key+'.png')).write_bytes(encode(im))
    save(rec)
    return dict(id=key,duplicate=False)


def update(obj):
    rec=load(obj['id'])
    rec['group']=group_name(obj['group'])
    boxes=obj['boxes']
    if not isinstance(boxes,list) or len(boxes)>200: raise ValueError('枠数の上限は200です。')
    for b in boxes:
        x,y,w,h,rot,z=[b[k] for k in ('x','y','w','h','rot','zone')]
        if (not all(type(t) is int for t in (x,y,w,h,rot,z)) or
            not (0<=x<=rec['w']-w and 0<=y<=rec['h']-h and min(w,h)>=5 and
                 rot in range(4) and z in range(len(ZONES)) and (b['tile'] in LABELS or (not b['ok'] and b['tile']=='?')) and type(b['ok']) is bool)):
            raise ValueError('範囲・向き・牌の記号を確認してください。')
    rec['boxes']=boxes
    rec['ready']=obj['ready'] is True
    if rec['ready']:
        if not boxes or not all(b['ok'] for b in boxes): raise ValueError('未確認の牌が残っています。')
        counts=Counter(b['tile'].removesuffix('r') for b in boxes)
        if max(counts.values())>4: raise ValueError('同じ牌が5枚以上あります。赤5を含めて確認してください。')
    save(rec)
    return dict(saved=True)


def export():
    approved=[r for r in records() if r['ready']]
    groups=list(dict.fromkeys(r['group'] for r in approved))
    if not groups: raise ValueError('まず1枚以上の画像を確認完了にしてください。')
    val=set(groups[-max(1,round(len(groups)*.2)):]) if len(groups)>1 else set()
    dest=OUT/time.strftime('%Y%m%d-%H%M%S')
    if dest.exists(): dest=OUT/(dest.name+'-'+str(time.time_ns()))
    dest.mkdir(parents=True)
    n=0
    with (dest/'index.jsonl').open('w',encoding='utf8') as log:
        for rec in approved:
            split='val' if rec['group'] in val else 'train'
            key=rec['id']
            im=read_image(DATA/(key+'.png'))
            lines=[]
            for i,b in enumerate(rec['boxes']):
                x,y,w,h=[b[k] for k in ('x','y','w','h')]
                coords=[(x+w/2)/rec['w'],(y+h/2)/rec['h'],w/rec['w'],h/rec['h']]
                lines.append(str(b['rot'])+' '+' '.join(f'{c:.8f}' for c in coords))
                path=dest/'classification'/split/b['tile']/f'{key}-{i:03d}.png'
                path.parent.mkdir(exist_ok=True,parents=True)
                path.write_bytes(encode(upright(im,b)))
                n+=1
            for folder,suffix,content in [('images','.png',(DATA/(key+'.png')).read_bytes()),
                                          ('labels','.txt',('\n'.join(lines)+'\n').encode())]:
                path=dest/'detection'/folder/split
                path.mkdir(exist_ok=True,parents=True)
                (path/(key+suffix)).write_bytes(content)
            log.write(json.dumps(dict(rec,split=split),ensure_ascii=False)+'\n')
    yaml='train: images/train\n'+('val: images/val\n' if val else 'val: null\n')+'names: [cw0, cw90, cw180, cw270]\n'
    (dest/'detection'/'tiles.yaml').write_text(yaml,encoding='utf8')
    (dest/'classes.json').write_text(json.dumps(dict(tiles=LABELS,zones=ZONES),ensure_ascii=False),encoding='utf8')
    return dict(folder=str(Path(OUT.name)/dest.name),images=len(approved),tiles=n,validation=sorted(val))


class Handler(BaseHTTPRequestHandler):
    def send_content(self,content,mime='application/json',status=200):
        if mime=='application/json': content=json.dumps(content).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def handle_request(self):
        host='127.0.0.1:'+str(self.server.server_port)
        if self.headers.get('Host')!=host or self.headers.get('Origin','http://'+host)!='http://'+host:
            return self.send_error(403)
        path=self.path
        if self.command=='GET':
            if path=='/': return self.send_content((STATIC/'index.html').read_bytes(),'text/html; charset=utf-8')
            if path=='/app.js': return self.send_content((STATIC/'app.js').read_bytes(),'application/javascript')
            if path=='/demo.png' or re.fullmatch('/tiles/[A-Za-z0-9]+[.]png',path):
                return self.send_content((STATIC/path[1:]).read_bytes(),'image/png')
            if re.fullmatch('/image/[0-9a-f]{64}',path):
                return self.send_content((DATA/(path[7:]+'.png')).read_bytes(),'image/png')
            if path=='/summary': return self.send_content(summary())
            if path=='/record/demo':
                im=read_image(STATIC/'demo.png')
                h,w=im.shape[:2]
                return self.send_content(dict(id='demo',w=w,h=h,boxes=propose(im),demo=True,ready=False))
            if path.startswith('/record/'): return self.send_content(load(path[8:]))
        else:
            if self.headers.get('X-Editor')!='tile-studio': return self.send_error(403)
            size=int(self.headers.get('Content-Length','0'))
            if not 0<=size<=32*1024**2: raise ValueError('32MB以下の画像を選んでください。')
            raw=self.rfile.read(size)
            with LOCK:
                if path=='/import': result=ingest(raw,unquote(self.headers['X-Group']))
                elif path=='/save': result=update(json.loads(raw))
                elif path=='/export': result=export()
                else: return self.send_error(404)
            return self.send_content(result)
        self.send_error(404)

    def do_GET(self):
        try: self.handle_request()
        except (ValueError,KeyError,TypeError,cv2.error,OSError) as e:
            self.send_content(dict(error=str(e)),status=400)
    do_POST=do_GET


if __name__=='__main__':
    DATA.mkdir(exist_ok=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    url=f'http://127.0.0.1:{server.server_port}/'
    print(url,'\nCtrl+C で終了します。',flush=True)
    if '--no-browser' not in sys.argv: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
