"""Conservative single-frame illumination correction, independent of file metadata."""
import cv2 as cv
import numpy as np


def ramp(x, start, end):
    t=np.clip((x-start)/(end-start),0,1)
    return t*t*(3-2*t)


def small(im,limit=512):
    h,w=im.shape[:2]
    scale=min(1,limit/max(h,w))
    return cv.resize(im,(max(1,round(w*scale)),max(1,round(h*scale))),interpolation=cv.INTER_AREA)


def smooth(x,sigma):
    # Limit wide convolution cost by using an image pyramid.
    if sigma<=5:
        return cv.GaussianBlur(x,(0,0),max(.6,sigma))
    h,w=x.shape[:2]
    k=sigma/4
    reduced=cv.resize(x,(max(1,round(w/k)),max(1,round(h/k))),interpolation=cv.INTER_AREA)
    return cv.resize(cv.GaussianBlur(reduced,(0,0),4),(w,h),interpolation=cv.INTER_LINEAR)


def broad_field(im):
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
        return np.zeros_like(y),0,np.zeros_like(y)
    near=smooth(energy,.027*span)
    surround=smooth(energy,.15*span)
    contrast=near-surround
    # Isolated bright pixels without a surrounding veil do not warrant correction.
    roughness=smooth(np.abs(y-smooth(y,.006*span)),.026*span)
    supported=source & (y>.955) & (contrast>.085) & (near>.47) & (roughness<.05)
    if supported.mean()<.0001:
        return np.zeros_like(y),0,np.zeros_like(y)
    distance=cv.distanceTransform(np.uint8(~supported),cv.DIST_L2,5)/span
    region=np.exp(-.5*(distance/.21)**2)
    # Feather the source support much more broadly than the light core.
    glow=smooth(region,.035*span)*(1-.87*ramp(roughness,.022,.085))
    darkness=1-ramp(float(np.median(y)),.43,.57)
    confidence=ramp(float(np.percentile(contrast[supported],85)),.08,.26)
    level=round(90*darkness*confidence)
    if level<25:
        return np.zeros_like(y),0,np.zeros_like(y)
    return np.float32(glow),int(level),np.float32(supported)


def local_sources(im):
    """Score each compact emitter against its own rings at several resolutions."""
    h,w=im.shape[:2]
    y=cv.cvtColor(im,cv.COLOR_BGR2GRAY).astype(np.float32)/255
    v=.7*y+.3*(im.max(2).astype(np.float32)/255)
    spots=np.zeros((h,w),np.float32)
    fields=np.zeros_like(spots)
    # Include the native resolution so a distant lamp is not averaged away.
    for factor in (1,2,4):
        if min(h,w)//factor<24:
            break
        a=cv.resize(v,(w//factor,h//factor),interpolation=cv.INTER_AREA)
        # At each scale require a local maximum, a bright inner ring and a
        # falling outer ring. A single hot pixel has no illuminated inner ring.
        fine=smooth(a,.85)
        mid=smooth(a,3)
        bg=smooth(a,12)
        candidates=(fine==cv.dilate(fine,np.ones((5,5),np.uint8))) & (a>.58)
        candidates&=(fine-mid>.055)&(mid-bg>.041)&(bg<.64)
        yy,xx=np.nonzero(candidates)
        if not len(xx):
            continue
        # Require a diffuse skirt in several directions to reject edges and
        # long planar highlights. Sample pairs along the same radial lines.
        theta=np.arange(16)*(2*np.pi/16)
        def ring(radius):
            u=np.clip(np.rint(xx[:,None]+radius*np.cos(theta)).astype(int),0,a.shape[1]-1)
            t=np.clip(np.rint(yy[:,None]+radius*np.sin(theta)).astype(int),0,a.shape[0]-1)
            return fine[t,u]
        inner,skirt,outer=ring(3),ring(7),ring(15)
        coverage=np.mean((inner-outer>.035)&(inner>.15),axis=1)
        strength=ramp(coverage,.28,.75)*ramp(a[yy,xx]-bg[yy,xx],.14,.42)
        strength*=ramp(mid[yy,xx]-bg[yy,xx],.04,.15)
        # Reflections broken by texture tend not to decay radially.
        decay=np.mean((inner>skirt)&(skirt>outer)&(skirt>.105),axis=1)
        strength*=ramp(decay,.12,.43)
        strength*=ramp(a[yy,xx],.59,.88)
        strength*=1-ramp(np.std(skirt,axis=1),.105,.24)
        strength[strength<.16]=0
        x=np.minimum(w-1,xx*factor+factor//2)
        z=np.minimum(h-1,yy*factor+factor//2)
        # Merge scale-space duplicates by retaining the strongest response.
        np.maximum.at(spots,(z,x),strength)
        # A scale-specific source footprint. Max blending keeps overlapping
        # lamps independent and prevents double subtraction in clusters.
        seeds=np.zeros_like(a)
        seeds[yy,xx]=strength
        core=cv.dilate(seeds,cv.getStructuringElement(cv.MORPH_ELLIPSE,(17,17)))
        fields=np.maximum(fields,cv.resize(smooth(core,6),(w,h)))
    return spots,fields


def detect(im):
    broad,level,cores=broad_field(im)
    spots,fields=local_sources(im)
    # Additional small-source mode for night scenes with no large emitter.
    if not level:
        gray=cv.cvtColor(small(im),cv.COLOR_BGR2GRAY)
        night=1-ramp(float(np.median(gray)),58,98)
        strong=np.count_nonzero(spots>.65)
        # Sparse point fields without a midtone surround lack visible haze.
        if strong>=2 and night>.3 and np.percentile(gray,90)>45:
            level=round(72*night)
    cores=cv.resize(cores,im.shape[1::-1],interpolation=cv.INTER_NEAREST)
    return broad,level,np.maximum(cores,spots),fields


def line_response(v,length=None):
    # A line opening retains ridges in the direction of a streak. Compare
    # against a wider surround to avoid darkening whole illuminated surfaces.
    length=length or (max(9,round(min(v.shape)*.085))|1)
    center=length//2
    ridge=np.zeros_like(v)
    for theta in np.linspace(0,np.pi,16,endpoint=False):
        kernel=np.zeros((length,length),np.uint8)
        x,y=np.rint(center*np.array([np.cos(theta),np.sin(theta)])).astype(int)
        cv.line(kernel,(center-x,center-y),(center+x,center+y),1)
        ridge=np.maximum(ridge,cv.morphologyEx(v,cv.MORPH_OPEN,kernel))
    return np.maximum(ridge-smooth(v,length*.32),0)


def correct(im,amount):
    """Estimate low-frequency scattered light and elongated streaks locally."""
    a=small(im).astype(np.float32)/255
    span=min(a.shape[:2])
    glow,level,sources,fields=detect(im)
    if not level:
        blank=np.zeros(im.shape[:2],np.uint8)
        return im.copy(),blank,blank,blank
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
    # Estimate smaller light plumes at native resolution. A directional
    # ridge can extend into the frame from an emitter outside the photo.
    src=im.astype(np.float32)/255
    y=cv.cvtColor(src,cv.COLOR_BGR2GRAY)
    energy=.65*y+.35*src.max(2)
    ridges=np.zeros_like(y)
    for factor in (1,2,4):
        if min(y.shape)//factor<24:
            break
        v=cv.resize(energy,(size[0]//factor,size[1]//factor),interpolation=cv.INTER_AREA)
        ridges=np.maximum(ridges,cv.resize(line_response(v,21),size))
    # Suppress texture responses in favour of smooth elongated light.
    rough=smooth(np.abs(y-smooth(y,1.2)),3)
    # Weber contrast also captures faint long rays against a dark surround.
    relative=ridges/(.06+smooth(energy,8))
    rays=np.maximum(ramp(ridges,.022,.15),ramp(relative,.045,.34))
    rays*=1-.78*ramp(rough,.018,.085)
    rays*=ramp(energy,.09,.29)
    streak=np.maximum(streak,.4*rays)
    local=smooth(src,4)
    floor=smooth(src,23)
    excess=np.maximum(local-.6*floor,0)
    veil=np.maximum(veil,excess*(.64*fields)[:,:,None])
    core=ramp(y,.61,.97)
    texture=np.abs(y-smooth(y,min(y.shape)*.003))
    protection=(1-core)*(1-.65*ramp(texture,.025,.13))
    reduction=np.minimum(veil+src*streak[:,:,None],src*.67)
    removal=reduction*(protection*amount/100)[:,:,None]
    corrected=np.uint8(np.rint(np.clip(src-removal,0,1)*255))
    mask=np.uint8(np.rint(removal.max(2)*255))
    # Guard actual reductions as well as protected cores and thin streaks.
    # Use a soft fringe outside this footprint to avoid hard borders.
    evidence_map=np.maximum.reduce([fields,sources,rays])
    # Preserve strongly suppressed pixels and source cores exactly. Taper
    # the permitted gain with distance, avoiding a hard dark ring in skies.
    fixed=(mask>=10)|(evidence_map>.25)|((mask>=6)&(energy>.18))
    distance=cv.distanceTransform(np.uint8(~fixed),cv.DIST_L2,5)
    width=max(6,min(size)*.055)
    guard=1-ramp(distance,width*.08,width*1.65)
    guard=np.maximum(guard,ramp(mask.astype(np.float32),0,10))
    return corrected,mask,np.uint8(np.rint(sources*255)),np.uint8(np.rint(guard*255))


def deflare(im,amount):
    return correct(im,amount)[:2]


def mark_sources(im,sources):
    """Group nearby detections for readability, keeping the raw mask separate."""
    overlay=im.copy()
    radius=max(2,round(min(sources.shape)*.004))
    kernel=cv.getStructuringElement(cv.MORPH_ELLIPSE,(radius*2+1,)*2)
    groups=cv.dilate(np.uint8(sources>0),kernel)
    contours,_=cv.findContours(groups,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
    cv.drawContours(overlay,contours,-1,(0,35,20),3,cv.LINE_AA)
    cv.drawContours(overlay,contours,-1,(100,255,110),1,cv.LINE_AA)
    return overlay


def protect(before,after,guard):
    """Never increase a protected channel, including after sharpening."""
    boost=cv.subtract(after,before)
    return cv.subtract(after,np.uint8(np.rint(boost*(guard.astype(np.float32)/255)[:,:,None])))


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

