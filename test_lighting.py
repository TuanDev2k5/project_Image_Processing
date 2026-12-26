import numpy as np
import vision
from test_studio import photo

def test_ordinary_scenes_no_glare():
    for name in ('coffee.png','chelsea.png','boat2.jpg'):
        assert vision.profile(photo(name))['glare']==0

def test_retinex_and_masks():
    im=photo('leuvenB.jpg')
    params=vision.profile(im)
    assert params['retinex']>0
    result=vision.restore(im,**params)
    assert result['restored'].shape==im.shape
    assert result['restored'].mean()>im.mean()
    assert not np.shares_memory(im,result['restored'])


def test_guard_preserves_darkening_and_limits_boost():
    import lighting
    before=photo('leuvenB.jpg')
    enhanced=lighting.retinex(before,100,80)
    guard=vision.cv.cvtColor(before,vision.cv.COLOR_BGR2GRAY)
    guard[guard>100]=255
    guard[guard<50]=0
    result=lighting.protect(before,enhanced,guard)
    assert np.all(result[guard==255]<=before[guard==255])
    assert np.array_equal(result[guard==0],enhanced[guard==0])
    assert np.all(result<=enhanced)

def test_local_peaks_follow_rotated_content():
    import lighting
    a=photo('boat1.jpg')[:400,:600]
    peaks,_=lighting.local_sources(a)
    rotated,_=lighting.local_sources(np.rot90(a).copy())
    assert peaks.any()
    kernel=np.ones((7,7),np.uint8)
    hits=vision.cv.dilate(np.rot90(rotated,-1).copy(),kernel)
    assert (hits[peaks>0]>0).mean()>.85
