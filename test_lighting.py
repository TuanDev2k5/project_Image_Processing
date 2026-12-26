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

