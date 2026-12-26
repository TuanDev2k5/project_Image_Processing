from pathlib import Path
import numpy as np
import vision
S=Path('samples')
def photo(n): return vision.decode(S/n)
boats=['boat2.jpg','boat1.jpg','boat3.jpg']
def test_align():
    imgs=list(map(photo,boats))
    for count in (2,3):
        out,state,info=vision.align(imgs[:count])
        print(state,info)
        assert state=='accepted' and out['panorama'].shape[1]>imgs[0].shape[1]
        assert out['valid1'].max()==255
    assert vision.align([imgs[0],photo('chelsea.png')])[1]=='rejected'

