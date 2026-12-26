import cv2 as cv
import lighting
import numpy as np
from PIL import Image, ImageOps

def decode(stream):
    try:
        with Image.open(stream,formats=['JPEG','PNG','WEBP']) as src:
            if min(src.size)<48 or src.width*src.height>24000000 or max(src.size)>8*min(src.size):
                raise ValueError()
            img=src
            if img.mode.startswith('I;16'):
                img=Image.fromarray((np.asarray(img,dtype=np.uint16)>>8).astype(np.uint8),mode='L')
            img.thumbnail((1280,1280))
            return cv.cvtColor(np.asarray(ImageOps.exif_transpose(img).convert('RGB')),cv.COLOR_RGB2BGR)
    except Exception as e:
        raise ValueError('Ảnh hỏng hoặc quá giới hạn. Chọn JPG, PNG, WebP từ 48 px, ≤24 MP, tỉ lệ ≤8:1.') from e

def corners(im):
    h,w=im.shape[:2]
    return np.float32([[0,0],[w,0],[w,h],[0,h]])

def align(images):
    first=_align(images)
    if len(images)!=3 or first[1]!='rejected':
        return first
    # A central view may overlap both others even when the outer views do not.
    for i in (1,2):
        order=[i]+[j for j in range(3) if j!=i]
        out,state,reason=_align([images[j] for j in order])
        if state=='accepted':
            sequence=', '.join(str(j+1) for j in order)
            return out,state,f'Thứ tự mới (mốc trước) {sequence}. {reason}'
    return first

def _align(images):
    ref=images[0]
    out={'reference':ref}
    def reject(reason,index=None):
        prefix=f'Ảnh {index} · ' if index is not None else ''
        return out,'rejected',f'{prefix}{reason}. Chọn ảnh tham chiếu hoặc tải lại.'
    if len(images)==1: return out,'single','Dùng ảnh đơn'
    sift=cv.SIFT_create(3500)
    key,desc=sift.detectAndCompute(ref,None)
    transforms=[np.eye(3)]
    bounds=[corners(ref)]
    stats=[]
    for i,im in enumerate(images[1:],2):
        k,d=sift.detectAndCompute(im,None)
        if desc is None or len(desc)<2 or d is None: return reject('Thiếu đặc trưng',i)
        pairs=cv.BFMatcher().knnMatch(d,desc,k=2)
        good=[a for a,b in pairs if a.distance<.74*b.distance]
        def show(label,matches):
            out[label+str(i)]=cv.drawMatches(im,k,ref,key,matches[:90],None,matchColor=(110,240,50),flags=2)
        show('raw',[a for a,b in pairs])
        show('ratio',good)
        if len(good)<12: return reject('Dưới 12 cặp sau lọc',i)
        a=np.float32([k[m.queryIdx].pt for m in good])
        b=np.float32([key[m.trainIdx].pt for m in good])
        H,inliers=cv.findHomography(a,b,cv.RANSAC,3)
        if H is None: return reject('Không xác định được phép chiếu',i)
        keep=inliers.ravel().astype(bool)
        show('inliers',[m for m,t in zip(good,keep) if t])
        stats.append(f'#{i} · {len(pairs)} → {len(good)} → {keep.sum()} inlier')
        if keep.sum()<12 or keep.mean()<.32 or cv.contourArea(cv.convexHull(b[keep]))<ref.size/300:
            return reject('Điểm khớp thiếu tin cậy',i)
        c=corners(im)
        poly=cv.perspectiveTransform(c[None],H)[0]
        w_h=np.hstack([c,np.ones((4,1),np.float32)])@H[2]
        signed_area=cv.contourArea(poly,oriented=True)
        if (not np.isfinite(poly).all() or not ((w_h>1e-6).all() or (w_h<-1e-6).all())
                or not cv.isContourConvex(poly) or not .14<signed_area/(im.size/3)<6):
            return reject('Phép chiếu biến dạng quá mức',i)
        bounds.append(poly)
        transforms.append(H)
    pts=np.vstack(bounds)
    lo=np.floor(pts.min(0))
    w,h=np.ceil(pts.max(0))-lo
    if w*h>5500000 or max(w,h)>4800: return reject('Khung ghép quá lớn')
    size=int(w),int(h)
    shift=np.eye(3)
    shift[:2,2]=-lo
    acc=np.zeros(size[::-1]+(3,),np.float32)
    total=np.zeros(size[::-1],np.float32)
    for i,(im,H) in enumerate(zip(images,transforms),1):
        warp=cv.warpPerspective(im,shift@H,size)
        mask=cv.warpPerspective(np.full(im.shape[:2],255,np.uint8),shift@H,size,flags=cv.INTER_NEAREST)
        out['warp'+str(i)]=warp
        out['valid'+str(i)]=mask
        if i==1: base=warp
        else: out['overlay'+str(i)]=cv.addWeighted(base,.5,warp,.5,0)
    warps=[out['warp'+str(i+1)] for i in range(len(images))]
    masks=[out['valid'+str(i+1)] for i in range(len(images))]
    # Minimize seam disagreement, then soften the transition over a few pixels.
    try:
        seams=cv.detail_DpSeamFinder('COLOR_GRAD').find(
            warps,[(0,0)]*len(images),[m.copy() for m in masks])
    except cv.error:
        seams=None
    for i,(warp,mask) in enumerate(zip(warps,masks)):
        if seams is None:
            wt=cv.distanceTransform(np.pad(mask,1),cv.DIST_L2,3)[1:-1,1:-1]
        else:
            seam=seams[i].get() if isinstance(seams[i],cv.UMat) else seams[i]
            wt=cv.GaussianBlur(np.float32(seam>0),(0,0),3)*(mask>0)
        acc+=warp*wt[:,:,None]
        total+=wt
    for warp,mask in zip(warps,masks):
        holes=(total<1e-5)&(mask>0)
        acc[holes]=warp[holes]
        total[holes]=1
    out['panorama']=np.uint8(np.clip(np.rint(acc/np.maximum(total[:,:,None],1e-5)),0,255))
    # Trim the least covered edge until every retained pixel has a source.
    covered=total>0
    left,top,right,bottom=0,0,size[0],size[1]
    while left<right and top<bottom:
        area=covered[top:bottom,left:right]
        ratios=[area[0].mean(),area[-1].mean(),area[:,0].mean(),area[:,-1].mean()]
        side=int(np.argmin(ratios))
        if ratios[side]==1: break
        if side==0: top+=1
        elif side==1: bottom-=1
        elif side==2: left+=1
        else: right-=1
    area=covered[top:bottom,left:right]
    if area.size<ref.size/6 or not area.all():
        del out['panorama']
        return reject('Thiếu vùng ảnh liên tục')
    out['full']=out['panorama']
    out['panorama']=out['full'][top:bottom,left:right]
    return out,'accepted',' | '.join(stats)

def choose_mode(im,mode):
    if mode not in ('auto','night','denoise','deblur','light'):
        raise ValueError('Chế độ phục hồi không hợp lệ.')
    if mode!='auto': return mode
    gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
    return 'night' if np.median(gray)<75 and gray.mean()<95 else 'denoise'

def profile(im):
    """Estimate settings from pixels alone, before any comparison with clean data."""
    gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
    # Bound intermediate memory on large panoramas. Retain original pixel scale.
    step=max(1,int(np.ceil(np.sqrt(gray.size/900000))))
    def gradient(sigma):
        y=cv.GaussianBlur(gray.astype(np.float32),(0,0),sigma)
        return cv.magnitude(cv.Sobel(y,cv.CV_32F,1,0),cv.Sobel(y,cv.CV_32F,0,1))[::step,::step].copy()
    fine=gradient(.7)
    coarse=gradient(2.1)
    flat=coarse<=np.percentile(coarse,40)
    # Robust noise estimate from second differences in low-gradient areas.
    kernel=np.float32([[1,-2,1],[-2,4,-2],[1,-2,1]])
    residual=cv.filter2D(im,cv.CV_32F,kernel)[::step,::step][flat]
    sigma=float(np.median(np.abs(residual))/(6*.67449))
    if sigma>=2 and min(im.shape[:2])>=64:
        # Bilinear warping and sensor demosaicing spread noise across 2x2 pixels.
        im2=cv.resize(im,(im.shape[1]//2,im.shape[0]//2),interpolation=cv.INTER_AREA)
        g2=cv.cvtColor(im2,cv.COLOR_BGR2GRAY)
        s2=max(1,int(np.ceil(np.sqrt(g2.size/900000))))
        y2=cv.GaussianBlur(g2.astype(np.float32),(0,0),2.1)
        c2=cv.magnitude(cv.Sobel(y2,cv.CV_32F,1,0),cv.Sobel(y2,cv.CV_32F,0,1))[::s2,::s2]
        f2=c2<=np.percentile(c2,40)
        r2=cv.filter2D(im2,cv.CV_32F,kernel)[::s2,::s2][f2]
        sigma=max(sigma,2*float(np.median(np.abs(r2))/(6*.67449)))
    edge=float(np.percentile(fine,98))
    spread=float(np.percentile(coarse,98))/max(edge,1)
    strength=int(np.clip(round(.84*sigma),0,26)) if sigma>=2 else 0
    # Diffuse edges survive reblurring. Avoid sharpening featureless or noisy areas.
    softness=np.clip((spread-.43)*2.8,0,1)
    detail=int(round(85*softness*min(1,edge/60)*np.clip(1-sigma/12,0,1)))
    mode=choose_mode(im,'auto')
    # Evaluate both shadows and highlights. Backlit subjects can be dark even
    # when the frame average looks normal.
    low,median,high=np.percentile(gray,[20,50,90])
    lift=int(np.clip(105-median,15,90)) if mode=='night' else 0
    if high>185 and low<55:
        lift=max(lift,round(.85*(55-low)))
    # Strong noise can bias exposure estimates and is amplified by gain.
    lift=round(lift*np.clip(1-max(0,sigma-4)/14,0,1))
    mode='night' if lift else 'denoise'
    # Only compress upper midtones when a broad part of the image is bright.
    highlights=int(np.clip((median-155)*.9+(high-225)*.45,0,70)) if high>220 else 0
    _,glare,_,_=lighting.detect(im)
    # Weight local contrast by exposure. Limit it in very noisy photographs.
    retinex=round(min(52,lift*.65+glare*.15)*max(0,1-sigma/24))
    return dict(mode=mode,strength=strength,lift=lift,detail=detail,
                highlights=highlights,glare=glare,retinex=retinex)

def recover_edges(pic,amount):
    """Limited Richardson-Lucy iterations for mild approximately Gaussian blur."""
    y=cv.cvtColor(pic,cv.COLOR_BGR2GRAY).astype(np.float32)+1
    estimate=y.copy()
    def psf(a): return cv.GaussianBlur(a,(0,0),1.15)
    for _ in range(5):
        estimate*=psf(y/np.maximum(psf(estimate),1))
        np.clip(estimate,1,256,out=estimate)
    delta=np.clip(estimate-y,-22,22)*(amount/100)
    return np.uint8(np.clip(np.rint(pic+delta[:,:,None]),0,255))

def shadows(pic,lift):
    # Use one gain per pixel to preserve hue. Saturated lamps get no gain.
    peak=pic.max(axis=2).astype(np.float32)/255
    field=cv.GaussianBlur(peak,(0,0),max(1,min(pic.shape[:2])*.008))
    signal=np.maximum(peak,field)
    gain=1+(lift/100)*3.6*(1-signal)**3
    gain=np.minimum(gain,1/np.maximum(peak,1/255))
    return np.clip(np.rint(pic*gain[:,:,None]),0,255).astype(np.uint8)

def restore(im,strength,gt=None,x=50,y=50,mode='denoise',lift=None,detail=0,highlights=0,glare=0,retinex=0):
    if lift is None:
        lift=65 if mode in ('night','light') else 0
    h,w=im.shape[:2]
    if gt is not None and im.shape!=gt.shape: raise ValueError('Ảnh sạch phải cùng khung và kích thước.')
    result={'original':im,'gaussian':cv.GaussianBlur(im,(5,5),1.2),
            'restored':cv.fastNlMeansDenoising(im,None,strength,7,15) if strength else im.copy()}
    mask=None
    if glare:
        corrected,mask,sources,guard=lighting.correct(im,glare)
        # Apply correction measured on the original before denoising can
        # smooth away tiny light sources. Do not amplify noise in the core.
        corrected=cv.subtract(result['restored'],cv.subtract(im,corrected))
        result['restored']=corrected
    if detail:
        result['restored']=recover_edges(result['restored'],detail)
        if mode!='night':
            result['gaussian']=cv.addWeighted(im,1.6,result['gaussian'],-.6,0)
    if mode in ('night','light') or highlights or glare or retinex:
        if lift or highlights:
            result['gaussian']=cv.LUT(im,np.uint8(np.rint(255*(np.arange(256)/255)**(1-lift*.005+highlights*.006))))
        if retinex:
            result['restored']=lighting.retinex(result['restored'],lift,retinex,mask)
        elif lift:
            result['restored']=shadows(result['restored'],lift)
        if highlights:
            # A monotonic S-curve shoulder, preserving true black and white.
            pic=result['restored']
            v=pic.max(axis=2).astype(np.float32)/255
            gain=1-(highlights/100)*1.8*v*v*(1-v)
            result['restored']=np.uint8(np.rint(pic*gain[:,:,None]))
    if mask is not None:
        result['restored']=lighting.protect(corrected,result['restored'],guard)
    r=min(h//2,w//2,96)
    cx,cy=int(np.clip(w*x/100,r,w-r)),int(np.clip(h*y/100,r,h-r))
    for name,pic in list(result.items()):
        result['crop_'+name]=pic[cy-r:cy+r,cx-r:cx+r]
        if gt is not None: result['error_'+name]=cv.absdiff(gt,pic)
    if mask is not None and mask.any():
        result.update(glare=mask,sources=sources,guard=guard,corrected=corrected,
                      marked=lighting.mark_sources(im,sources))
    return result

