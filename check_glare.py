"""Optional test on Flare7K authors' five public inputs. No clean targets assumed."""
from pathlib import Path
import hashlib
import requests
import numpy as np
from vision import cv,profile,restore,decode

base='https://raw.githubusercontent.com/ykdai/Flare7K/main/test/test_images/'
digests=[
    'c3458536dc9dafe1de5785b93cfe945410dc24d0bc2697dcbf47dc8c11962cd4',
    '555fa408c1e1ec4c076e794faaeb51ffeccd72d58163215f6c67b08ba1eb43cc',
    '1fd2276aebee979c154775a0ff0b478387daf1cdb2045aa286b3fa923a599871',
    '69019cc59debbf157b8802435eff39e689f026f2816ba97437c2f22d29069a47',
    '8dc449f8cdfb9fd536dbdb46b7acb36e06edad9396db6aca290d9a72f3401d66'
]
if __name__=='__main__':
    cv.setNumThreads(4)
    folder=Path('tmp')
    folder.mkdir(exist_ok=True)
    for i,digest in enumerate(digests,1):
        path=folder/f'input{i}.png'
        if not path.exists():
            r=requests.get(base+path.name,timeout=45)
            r.raise_for_status()
            if hashlib.sha256(r.content).hexdigest()!=digest: raise ValueError('Check upstream image')
            path.write_bytes(r.content)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
        im=decode(path)
        params=profile(im)
        assert params['glare']>0
        out=restore(im,**params)
        assert out['glare'].max()>0 and np.isfinite(out['restored']).all()
        protected=out['guard']==255
        assert protected.any() and out['sources'].any()
        assert np.all(out['restored'][protected]<=out['corrected'][protected])
        assert np.all(protected[out['glare']>=10])
        assert profile(np.rot90(im).copy())['glare']>0
        assert profile(cv.resize(im,None,fx=.5,fy=.5,interpolation=cv.INTER_AREA))['glare']>0
        print(path.name,'detected, rotated and reduced',params['glare'])

