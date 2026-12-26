"""Conservative single-frame illumination correction, independent of file metadata."""
import cv2 as cv
import numpy as np


def ramp(x, start, end):
    t=np.clip((x-start)/(end-start),0,1)
    return t*t*(3-2*t)


def small(im,limit=512):
    h,w=im.shape[:2]
    scale=min(1,limit/max(h,w))
    return cv.resize(im,(round(w*scale),round(h*scale)),interpolation=cv.INTER_AREA)


def smooth(x,sigma):
    # Limit wide convolution cost by using an image pyramid.
    if sigma<=5:
        return cv.GaussianBlur(x,(0,0),max(.6,sigma))
    h,w=x.shape[:2]
    k=sigma/4
    reduced=cv.resize(x,(max(1,round(w/k)),max(1,round(h/k))),interpolation=cv.INTER_AREA)
    return cv.resize(cv.GaussianBlur(reduced,(0,0),4),(w,h),interpolation=cv.INTER_LINEAR)


def evidence(im):
    """Support around compact bright emitters surrounded by a diffuse glow."""
    a=small(im).astype(np.float32)/255
    h,w=a.shape[:2]
    span=min(h,w)
    y=cv.cvtColor(a,cv.COLOR_BGR2GRAY)
    peak=a.max(2)
    energy=.6*peak+.4*y
    cores=np.uint8((y>.83)&(peak>.93))
    count,labels,stats,_=cv.connectedComponentsWithStats(cores)
    valid=(stats[:,4]>=2)&(stats[:,4]<.008*h*w)
    valid[0]=False
    source=valid[labels]
    if not source.any():
        return np.zeros_like(y),0
    near=smooth(energy,.027*span)
    surround=smooth(energy,.15*span)
    contrast=near-surround
    # Isolated bright pixels without a surrounding veil do not warrant correction.
    roughness=smooth(np.abs(y-smooth(y,.006*span)),.026*span)
    supported=source & (y>.955) & (contrast>.085) & (near>.47) & (roughness<.05)
    if supported.mean()<.0001:
        return np.zeros_like(y),0
    distance=cv.distanceTransform(np.uint8(~supported),cv.DIST_L2,5)/span
    region=np.exp(-.5*(distance/.21)**2)
    # Feather the source support much more broadly than the light core.
    glow=smooth(region,.035*span)*(1-.87*ramp(roughness,.022,.085))
    darkness=1-ramp(float(np.median(y)),.43,.71)
    confidence=ramp(float(np.percentile(contrast[supported],85)),.08,.26)
    level=round(90*darkness*confidence)
    if level<25:
        return np.zeros_like(y),0
    return np.float32(glow),int(level)


def line_response(v):
    # A line opening retains ridges in the direction of a streak. Compare
    # against a wider surround to avoid darkening whole illuminated surfaces.
    length=max(9,round(min(v.shape)*.085))|1
    center=length//2
    ridge=np.zeros_like(v)
    for theta in np.linspace(0,np.pi,16,endpoint=False):
        kernel=np.zeros((length,length),np.uint8)
        x,y=np.rint(center*np.array([np.cos(theta),np.sin(theta)])).astype(int)
        cv.line(kernel,(center-x,center-y),(center+x,center+y),1)
        ridge=np.maximum(ridge,cv.morphologyEx(v,cv.MORPH_OPEN,kernel))
    return np.maximum(ridge-smooth(v,length*.32),0)


def deflare(im,amount):
    """Estimate low-frequency scattered light and elongated streaks locally."""
    a=small(im).astype(np.float32)/255
    span=min(a.shape[:2])
    glow,_=evidence(im)
    if not glow.any():
        return im.copy(),np.zeros(im.shape[:2],np.uint8)
    v=a.max(2)
    # Wider support for streaks than for the circular halo.
    rays=line_response(.6*v+.4*cv.cvtColor(a,cv.COLOR_BGR2GRAY))
    reach=smooth(glow,.1*span)
    streak=np.minimum(rays*1.4,.23)*ramp(reach,.06,.42)
    field=smooth(a,.033*span)
    # Subtract the estimated additive veil per channel. A fractional floor
    # avoids clipping faint details and the hue of the light source.
    # A strongly chromatic veil is often a saturated LED or neon source.
    # Estimate excess independently of which colour channel is dominant.
    chroma=field.max(2)-field.min(2)
    veil=np.maximum(field-.06,0)*(glow*(.34+.46*chroma))[:,:,None]
    size=im.shape[1::-1]
    veil=cv.resize(veil,size)
    streak=cv.resize(streak,size)
    src=im.astype(np.float32)/255
    y=cv.cvtColor(src,cv.COLOR_BGR2GRAY)
    core=ramp(y,.53,.96)
    texture=np.abs(y-smooth(y,min(y.shape)*.003))
    protection=(1-core)*(1-.65*ramp(texture,.025,.13))
    reduction=np.minimum(veil+src*streak[:,:,None],src*.67)
    removal=reduction*(protection*amount/100)[:,:,None]
    corrected=np.uint8(np.rint(np.clip(src-removal,0,1)*255))
    return corrected,np.uint8(np.rint(removal.max(2)*255))


def retinex(im,lift,amount,glare_mask=None):
    """Multi-scale log reflectance, applied as a shared, bounded RGB gain."""
    span=min(im.shape[:2])
    # Bilateral smoothing limits noise amplification in deep shadows.
    filtered=cv.bilateralFilter(im,5,18,2)
    gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY).astype(np.float32)/255
    mix=(1-ramp(gray,.04,.38))*(amount/100)
    rgb=(im*(1-mix[:,:,None])+filtered*mix[:,:,None]).astype(np.float32)/255
    y=cv.cvtColor(rgb,cv.COLOR_BGR2GRAY)
    peak=rgb.max(2)
    log_y=np.log(.035+y)
    reflectance=np.zeros_like(y)
    for scale in (.012,.055,.18):
        reflectance+=(log_y-np.log(.035+smooth(y,span*scale)))/3
    # Compress illumination, keep local structure and avoid boosting true black.
    shadow=(1-peak)**3
    response=np.exp(np.clip(reflectance,-.55,.55)*amount/100)
    gain=(1+shadow*(lift/100)*3.15)*response
    gain=1+(gain-1)*(1-ramp(peak,.65,.98))
    if glare_mask is not None:
        gain=1+(gain-1)*np.exp(-glare_mask.astype(np.float32)/26)
    gain=np.minimum(np.clip(gain,.7,3.15),1/np.maximum(peak,1/255))
    return np.uint8(np.rint(np.clip(rgb*gain[:,:,None],0,1)*255))

