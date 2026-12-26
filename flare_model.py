"""CPU inference with the S-Lab Flare7K++ six-channel checkpoint.

Source: https://github.com/ykdai/Flare7K (test.py and test_large.py).
Use restricted to non-commercial purposes. See LICENSE-Flare7K.
"""
from functools import lru_cache
import cv2 as cv
import numpy as np

from fetch import ROOT, files, valid

SIZE=512


@lru_cache(maxsize=1)
def load():
    import torch
    from uformer_net import Uformer
    torch.set_num_threads(4)
    file=ROOT/'flarepp.pth'
    if not valid(file,files[file.name][1]):
        raise ValueError('Thiếu hoặc hỏng trọng số Flare7K++. Chạy setup.cmd.')
    data=torch.load(file,weights_only=True,map_location='cpu')
    weights=data.get('params_ema',data.get('params',data))
    net=Uformer(img_size=SIZE,img_ch=3,output_ch=6)
    net.load_state_dict(weights,strict=True)
    return net.eval()


def infer_tile(bgr):
    import torch
    model=load()
    x=torch.from_numpy(cv.cvtColor(bgr,cv.COLOR_BGR2RGB)).permute(2,0,1)[None].float()/255
    with torch.inference_mode():
        prediction=model(x)[0].permute(1,2,0).numpy()
    if prediction.shape!=(SIZE,SIZE,6) or not np.isfinite(prediction).all():
        raise ValueError('Uformer trả kết quả không hợp lệ.')
    return np.ascontiguousarray(prediction[:,:,[2,1,0,5,4,3]])


def predict(im,progress=None):
    """Preserve aspect ratio. Blend overlapping estimates, not input pixels."""
    h,w=im.shape[:2]
    portrait=h>w
    long_side=round(max(h,w)*SIZE/min(h,w))
    wh=(SIZE,long_side) if portrait else (long_side,SIZE)
    resized=cv.resize(im,wh,interpolation=cv.INTER_AREA if min(h,w)>=SIZE else cv.INTER_CUBIC)
    starts=np.linspace(0,long_side-SIZE,1+int(np.ceil((long_side-SIZE)/(SIZE*.75)))).round().astype(int)
    out=np.zeros((*resized.shape[:2],6),np.float32)
    weights=np.zeros(resized.shape[:2],np.float32)
    taper=np.maximum(.02,np.sin(np.linspace(0,np.pi,SIZE,dtype=np.float32))**2)
    taper=taper[:,None] if portrait else taper[None,:]
    for index,start in enumerate(starts):
        if progress: progress(index,len(starts))
        region=np.s_[start:start+SIZE,:] if portrait else np.s_[:,start:start+SIZE]
        tile=infer_tile(resized[region])
        out[region]+=tile*taper[:,:,None]
        weights[region]+=taper
    out/=weights[:,:,None]
    clean=np.uint8(np.clip(np.rint(255*out[:,:,:3]),0,255))
    flare=np.uint8(np.clip(np.rint(255*out[:,:,3:]),0,255))
    # Transfer the low-resolution residual to preserve original texture.
    delta=resized.astype(np.float32)-clean.astype(np.float32)
    delta=cv.resize(delta,(w,h),interpolation=cv.INTER_CUBIC)
    recovered=np.uint8(np.clip(np.rint(im-delta),0,255))
    return recovered,cv.resize(flare,(w,h),interpolation=cv.INTER_CUBIC)

