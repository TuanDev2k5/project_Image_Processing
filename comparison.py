from pathlib import Path
from vision import decode,restore,cv
import numpy as np
cv.setNumThreads(4)
photo=decode(Path('samples/0001_18.png'))
out=restore(photo,24)
keys=['original','gaussian','restored']
cv.imwrite('evidence/detail.png',np.hstack([out['crop_'+k] for k in keys]))
for k in keys:
    gray=cv.cvtColor(out[k],cv.COLOR_BGR2GRAY)
    print(k,'mean absolute change vs input',round(cv.absdiff(out[k],photo).mean(),3),
        'Laplacian variance',round(cv.Laplacian(gray,cv.CV_64F).var(),3))


