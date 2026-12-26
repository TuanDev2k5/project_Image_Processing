import cv2 as cv
import numpy as np
from PIL import Image, ImageOps

def decode(stream):
    try:
        with Image.open(stream,formats=['JPEG','PNG','WEBP']) as src:
            if min(src.size)<48 or src.width*src.height>24000000 or max(src.size)>8*min(src.size):
                raise ValueError()
            src.thumbnail((1280,1280))
            return cv.cvtColor(np.asarray(ImageOps.exif_transpose(src).convert('RGB')),cv.COLOR_RGB2BGR)
    except Exception as e:
        raise ValueError('Ảnh hỏng hoặc quá giới hạn. Chọn JPG, PNG, WebP từ 48 px, ≤24 MP, tỉ lệ ≤8:1.') from e

def corners(im):
    h,w=im.shape[:2]
    return np.float32([[0,0],[w,0],[w,h],[0,h]])

def align(images):
    ref=images[0]
    out={'reference':ref}
    def reject(reason):
        return out,'rejected',f'Ảnh {i} · {reason}. Chọn ảnh tham chiếu hoặc tải lại.'
    if len(images)==1: return out,'single','Dùng ảnh đơn'
    sift=cv.SIFT_create(3500)
    key,desc=sift.detectAndCompute(ref,None)
    transforms=[np.eye(3)]
    bounds=[corners(ref)]
    stats=[]
    for i,im in enumerate(images[1:],2):
        k,d=sift.detectAndCompute(im,None)
        if desc is None or len(desc)<2 or d is None: return reject('Thiếu đặc trưng')
        pairs=cv.BFMatcher().knnMatch(d,desc,k=2)
        good=[a for a,b in pairs if a.distance<.74*b.distance]
        def show(label,matches):
            out[label+str(i)]=cv.drawMatches(im,k,ref,key,matches[:90],None,matchColor=(110,240,50),flags=2)
        show('raw',[a for a,b in pairs])
        show('ratio',good)
        if len(good)<12: return reject('Dưới 12 cặp sau lọc')
        a=np.float32([k[m.queryIdx].pt for m in good])
        b=np.float32([key[m.trainIdx].pt for m in good])
        H,inliers=cv.findHomography(a,b,cv.RANSAC,3)
        if H is None: return reject('Không xác định được phép chiếu')
        keep=inliers.ravel().astype(bool)
        show('inliers',[m for m,t in zip(good,keep) if t])
        stats.append(f'#{i} · {len(pairs)} → {len(good)} → {keep.sum()} inlier')
        if keep.sum()<12 or keep.mean()<.32 or cv.contourArea(cv.convexHull(b[keep]))<ref.size/300:
            return reject('Điểm khớp thiếu tin cậy')
        poly=cv.perspectiveTransform(corners(im)[None],H)[0]
        if not np.isfinite(poly).all() or not cv.isContourConvex(poly) or not .14<cv.contourArea(poly)/(im.size/3)<6:
            return reject('Phép chiếu biến dạng quá mức')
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
        wt=cv.distanceTransform(np.pad(mask,1),cv.DIST_L2,3)[1:-1,1:-1]
        acc+=warp*wt[:,:,None]
        total+=wt
        out['warp'+str(i)]=warp
        out['valid'+str(i)]=mask
        if i==1: base=warp
        else: out['overlay'+str(i)]=cv.addWeighted(base,.5,warp,.5,0)
    out['panorama']=np.uint8(np.clip(acc/np.maximum(total[:,:,None],.01),0,255))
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
    if area.size<ref.size/6 or not area.all():
        del out['panorama']
        return reject('Thiếu vùng ảnh liên tục')
    out['full']=out['panorama']
    out['panorama']=out['full'][top:bottom,left:right]
    return out,'accepted',' | '.join(stats)

def choose_mode(im,mode):
    if mode not in ('auto','night','denoise'):
        raise ValueError('Chế độ phục hồi không hợp lệ.')
    if mode!='auto': return mode
    gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
    return 'night' if np.median(gray)<75 and gray.mean()<95 else 'denoise'

def shadows(pic,lift):
    # Use one gain per pixel to preserve hue. Saturated lamps get no gain.
    peak=pic.max(axis=2).astype(np.float32)/255
    field=cv.GaussianBlur(peak,(0,0),6)
    signal=np.maximum(peak,field)
    gain=1+(lift/100)*3.6*(1-signal)**3
    gain=np.minimum(gain,1/np.maximum(peak,1/255))
    return np.clip(np.rint(pic*gain[:,:,None]),0,255).astype(np.uint8)

def restore(im,strength,gt=None,x=50,y=50,mode='denoise',lift=65):
    h,w=im.shape[:2]
    if gt is not None and im.shape!=gt.shape: raise ValueError('Ảnh sạch phải cùng khung và kích thước.')
    result={'original':im,'gaussian':cv.GaussianBlur(im,(5,5),1.2),
            'restored':cv.fastNlMeansDenoisingColored(im,None,strength,strength,7,15)}
    if mode=='night':
        result['gaussian']=cv.LUT(im,np.uint8(np.rint(255*(np.arange(256)/255)**(1-lift*.005))))
        result['restored']=shadows(result['restored'],lift)
    r=min(h//2,w//2,96)
    cx,cy=int(np.clip(w*x/100,r,w-r)),int(np.clip(h*y/100,r,h-r))
    for name,pic in list(result.items()):
        result['crop_'+name]=pic[cy-r:cy+r,cx-r:cx+r]
        if gt is not None: result['error_'+name]=cv.absdiff(gt,pic)
    return result

