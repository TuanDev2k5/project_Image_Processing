import cv2 as cv
import numpy as np
import onnxruntime as ort
from functools import lru_cache
from tokenizers import Tokenizer
from fetch import ROOT,files,valid

@lru_cache
def ready(name):
    return valid(ROOT/name,files[name][1])

@lru_cache
def session(name):
    if not ready(name+'.onnx'): raise ValueError('Thiếu model. Chạy setup.cmd rồi khởi động lại.')
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=4
    opt.enable_cpu_mem_arena=False
    return ort.InferenceSession(str(ROOT/(name+'.onnx')),opt,providers=['CPUExecutionProvider'])

def tensor(im,mean,std):
    rgb=im[:,:,::-1].astype('float32')/255
    return np.ascontiguousarray(((rgb-np.float32(mean))/np.float32(std)).transpose(2,0,1)[None])

def depth(im):
    h,w=im.shape[:2]
    size=tuple(max(84,round(d*37/max(h,w))*14) for d in (w,h))
    x=tensor(cv.resize(im,size,interpolation=cv.INTER_CUBIC),[.485,.456,.406],[.229,.224,.225])
    z=session('depth').run(None,{'pixel_values':x})[0][0]
    a,b=np.percentile(z,[2,98])
    return cv.resize(np.clip((z-a)/max(b-a,1e-6),0,1).astype('float32'),(w,h))

def threshold(z):
    # Otsu separates depth clusters. Limit sensitivity to small extreme regions.
    t,_=cv.threshold(np.uint8(z*255),0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)
    lo,hi=np.percentile(z,[20,85])
    return float(np.clip(np.clip(t/255,lo,hi),.01,.99))

def focus(im,z,radius,cut,subject=None):
    if subject is None:
        m=np.clip((z-cut+.12)/.24,0,1)
        m=m*m*(3-2*m)
    else:
        # Let the object silhouette override inconsistent monocular depth.
        m=np.clip((subject-.12)/.76,0,1)
    m=cv.GaussianBlur(m,(0,0),max(.65,min(im.shape[:2])/600))
    fg=m[:,:,None]
    if radius:
        def blur(x): return cv.GaussianBlur(x,(0,0),radius)
        bg=blur(im*(1-fg))/np.maximum(blur(1-m)[:,:,None],.0001)
        if subject is not None:
            # Farther surfaces receive more blur even at equal mask probability.
            weight=(1-.45*z)[:,:,None]
            bg=bg*weight+im*(1-weight)
        effect=np.clip(np.rint(im*fg+bg*(1-fg)),0,255).astype('uint8')
    else: effect=im.copy()
    edge=im.copy()
    cv.drawContours(edge,cv.findContours(np.uint8(m>.5),cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0],-1,(30,255,175),2)
    return dict(depth=cv.applyColorMap(np.uint8(255*z),cv.COLORMAP_INFERNO),mask=np.uint8(m*255),edge=edge,effect=effect)

@lru_cache(maxsize=2)
def _tokenizer(path):
    return Tokenizer.from_file(path)

def embed(value):
    if isinstance(value,str):
        if not value.strip(): raise ValueError('Nhập mô tả bằng tiếng Anh.')
        if not ready('tokenizer.json'): raise ValueError('Thiếu tokenizer. Chạy setup.cmd.')
        ids=_tokenizer(str(ROOT/'tokenizer.json')).encode(value.strip().lower()).ids
        if len(ids)>77: raise ValueError('Hãy rút ngắn mô tả xuống 77 token.')
        vec=session('text').run(None,{'input_ids':np.array([ids],dtype=np.int64)})[0][0]
    else:
        h,w=value.shape[:2]
        r=min(h,w)
        crop=value[(h-r)//2:(h+r)//2,(w-r)//2:(w+r)//2]
        x=tensor(cv.resize(crop,(224,224),interpolation=cv.INTER_CUBIC),
                 [.48145466,.4578275,.40821073],[.26862954,.26130258,.27577711])
        vec=session('vision').run(None,{'pixel_values':x})[0][0]
    norm=float(np.linalg.norm(vec))
    return (vec/np.float32(max(norm,1e-12))).astype(np.float32)


