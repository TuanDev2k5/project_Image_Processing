"""Recreate the test corpus from upstream sources."""
import hashlib,json,requests,io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

root=Path(__file__).parent/'samples'
root.mkdir(exist_ok=True)
manifest=root.parent/'manifest.json'
prior=json.loads(manifest.read_text()) if manifest.exists() else {}
sources={}
def add(repo,names,terms):
    for n in names.split():
        sources[n]=('https://raw.githubusercontent.com/'+repo+'/'+n,terms)
add('opencv/opencv_extra/4.x/testdata/stitching','boat1.jpg boat2.jpg boat3.jpg','OpenCV stitching test data. No separate image license stated. Local evaluation only. Do not redistribute originals.')
add('opencv/opencv/4.x/samples/data','leuvenB.jpg text_motion.jpg','OpenCV samples (Apache-2.0 repository). Individual photo rights unconfirmed. Local tests only.')
add('scikit-image/scikit-image/v0.24.0/skimage/data','astronaut.png hubble_deep_field.jpg','NASA, public domain per https://scikit-image.org/docs/stable/api/skimage.data.html')
add('scikit-image/scikit-image/v0.24.0/skimage/data','chelsea.png coffee.png','CC0 per https://scikit-image.org/docs/stable/api/skimage.data.html (Chelsea by Stefan van der Walt, coffee by Rachel Michetti)')
add('cszn/FFDNet/master/figs','0001_18.png','Darmstadt Noise Dataset real noisy crop via FFDNet authors. Research evaluation only. No redistribution assumed.')
def get(name):
    url,terms=sources[name]
    path=root/name
    if path.exists(): raw=path.read_bytes()
    else:
        r=requests.get(url,timeout=60)
        r.raise_for_status()
        raw=r.content
    img=Image.open(io.BytesIO(raw))
    img.load()
    sha=hashlib.sha256(raw).hexdigest()
    if name in prior and prior[name]['sha256']!=sha: raise ValueError('Hash mismatch: '+name)
    if not path.exists(): path.write_bytes(raw)
    print(name,img.size)
    return name,dict(url=url,terms=terms,size=img.size,sha256=sha)
if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool: records=dict(pool.map(get,sources))
    manifest.write_text(json.dumps(records,indent=2))

    for name in ("coffee.png","chelsea.png","astronaut.png"): (root.parent/"static"/name).write_bytes((root/name).read_bytes())

