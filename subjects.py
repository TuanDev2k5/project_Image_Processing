"""Foreground segmentation in normalized image coordinates."""
import cv2 as cv
import numpy as np
from models import session

def salient(im):
    h,w=im.shape[:2]
    rgb=cv.cvtColor(im,cv.COLOR_BGR2RGB)
    x=cv.resize(rgb,(640,640),interpolation=cv.INTER_AREA).astype(np.float32)/255-.5
    score=session('subject').run(['output'],{'input':x.transpose(2,0,1)[None]})[0][0,0]
    return cv.resize(score,(w,h)).clip(0,1)

def encode(im):
    h,w=im.shape[:2]
    scale=1024/max(w,h)
    size=max(1,round(w*scale)),max(1,round(h*scale))
    rgb=cv.cvtColor(cv.resize(im,size),cv.COLOR_BGR2RGB).astype(np.float32)
    return session('encoder').run(None,{'input_image':rgb})[0]

def validate(points):
    if not isinstance(points,list) or not 1<=len(points)<=16:
        raise ValueError('Chọn từ 1 đến 16 điểm.')
    for p in points:
        if (not isinstance(p,list) or len(p)!=3 or
            not all(type(v) in (int,float) and 0<=v<=1 for v in p) or p[2] not in (0,1)):
            raise ValueError('Điểm chọn không hợp lệ.')
    if points[0][2]!=1: raise ValueError('Chọn chủ thể trước khi loại nền.')

def segment(embedding,shape,points):
    validate(points)
    h,w=shape[:2]
    scale=1024/max(h,w)
    size=np.float32([round(w*scale),round(h*scale)])
    coords=np.float32([p[:2] for p in points]+[[0,0]])*size
    labels=np.float32([[p[2] for p in points]+[-1]])
    inputs=dict(image_embeddings=embedding,point_coords=coords[None],point_labels=labels,
                mask_input=np.zeros((1,1,256,256),np.float32),has_mask_input=np.zeros(1,np.float32),
                orig_im_size=np.float32([h,w]))
    masks,scores=session('decoder').run(['masks','iou_predictions'],inputs)
    # Prefer masks that respect the clicks. Do not select the whole frame.
    rank=scores[0].copy()
    for x,y,label in points:
        inside=masks[0,:,min(h-1,int(y*h)),min(w-1,int(x*w))]>0
        rank-=2*(inside!=label)
    area=(masks[0]>0).mean(axis=(1,2))
    rank[(area>.985)|(area<.0001)]-=3
    best=int(np.argmax(rank))
    if rank[best]<0: raise ValueError('Chưa tách được vùng chọn. Thử điểm khác bên trong vật thể.')
    logits=masks[0,best]
    _,components=cv.connectedComponents(np.uint8(logits>0))
    keep={components[min(h-1,int(y*h)),min(w-1,int(x*w))] for x,y,l in points if l==1}
    keep.discard(0)
    support=np.isin(components,list(keep))
    return np.float32(support)/(1+np.exp(-np.clip(4*logits,-20,20)))

