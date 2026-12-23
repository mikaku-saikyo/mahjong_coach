"""Propose regions and provisional labels. No proposal is ground truth."""
from pathlib import Path
from functools import lru_cache
import cv2
import numpy as np

STATIC = Path(__file__).resolve().parent / 'static'
LABELS = [str(n)+s for s in 'mps' for n in range(1,10)] + list('ESWNPFC') + ['5mr','5pr','5sr']
ZONES = ['手牌','自家の河','下家の河','対面の河','上家の河','副露','ドラ表示牌','その他']


def read_image(path):
    return cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)


def upright(im, box):
    x,y,w,h = [box[k] for k in ('x','y','w','h')]
    return np.ascontiguousarray(np.rot90(im[y:y+h,x:x+w], -box['rot']))


def feature(im):
    h,w = im.shape[:2]
    dy,dx = max(1,h//28),max(1,w//24)
    ink = np.clip((202-im[dy:h-dy,dx:w-dx].astype(np.float32))/165,0,1)
    yy,xx = np.where(ink.max(2)>.40)
    if len(xx)<max(2,ink.shape[0]*ink.shape[1]*.009):
        return np.zeros((32,24,3),np.float32)
    crop = ink[yy.min():yy.max()+1,xx.min():xx.max()+1]
    f = cv2.GaussianBlur(cv2.resize(crop,(24,32),interpolation=cv2.INTER_AREA),(5,5),1.1)
    return f/(np.linalg.norm(f)+1e-6)


@lru_cache(maxsize=1)
def references():
    return np.stack([feature(read_image(STATIC/'tiles'/(t+'.png'))) for t in LABELS])


def suggest(face):
    d = (references()-feature(face))**2
    d[:9,:15] *= 1.7
    return LABELS[int(np.argmin(d.sum((1,2,3))))]


def propose(im):
    height,width = im.shape[:2]
    # Ignore saturated borders. Keep separate light faces even on a dark table.
    gray = im.min(axis=2)
    mask = ((gray>169)&((im.max(axis=2)-gray)<45)).astype(np.uint8)
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)) if height>800 and np.count_nonzero(mask)<.12*mask.size else mask
    regions = cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]
    found=[]
    for contour in regions:
        x,y,w,h=cv2.boundingRect(contour)
        if min(w,h)<max(7,height*.018) or max(w,h)>height*.17: continue
        if min(w,h)/max(w,h)<.37 or cv2.contourArea(contour)<.53*w*h: continue
        u,v=(x+w/2)/width,(y+h/2)/height
        if v>.78 and h>height*.075 and h>w and .03<u<.96:
            zone,rot=0,0
        elif .24<u<.76 and .10<v<.79:
            if (u>.59 and v<.5) or (u>.55 and w>h*1.28): zone,rot=2,1
            elif (u<.41 and v>.24) or (u<.45 and w>h*1.28): zone,rot=4,3
            elif v>.47: zone,rot=1,0
            else: zone,rot=3,2
        elif u<.13 and v<.13 and h>w:
            zone,rot=6,0
        elif (u>.72 and v>.76) or (u>.73 and v<.22) or (u<.23 and v>.56) or (.15<u<.41 and v<.13):
            zone,rot=5,(0 if v>.76 and u>.5 else 1 if u>.73 else 2 if v<.2 else 3)
        else: continue
        if zone in (1,2,3,4) and ((rot%2 and w/h<1.25) or (not rot%2 and w/h>1.53)):
            rot=(rot+1)%4
        box=dict(x=x,y=y,w=w,h=h,zone=zone,rot=rot,ok=False)
        found.append(box)
    found.sort(key=lambda b:(b['zone'], b['x'] if b['zone']==0 else b['y'],b['x']))
    for b in found[:128]:
        b['tile']=suggest(upright(im,b))
    return found[:128]
