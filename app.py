import os, sqlite3, logging, re, shutil, tempfile, zipfile
from contextlib import closing
from threading import RLock
from uuid import uuid4
from pathlib import Path
from urllib.parse import quote
from flask import Flask, request, send_from_directory, send_file, abort
from werkzeug.exceptions import HTTPException
import cv2 as cv
import numpy as np
import models, vision, subjects, json

app=Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=64000000,TRUSTED_HOSTS=['localhost','127.0.0.1'])
root=Path(os.environ.get('STUDIO_DATA',Path(__file__).parent/'runtime')).resolve()
runs=root/'runs'
library=root/'collection'
for path in (runs,library): path.mkdir(parents=True,exist_ok=True)
lock=RLock()
logging.basicConfig(level=logging.INFO)
cv.setNumThreads(4)

def db():
    c=sqlite3.connect(root/'index.db')
    c.execute('CREATE TABLE IF NOT EXISTS photos (name TEXT PRIMARY KEY, embedding BLOB NOT NULL)')
    return c
db().close()

@app.before_request
def check():
    if request.method=='POST' and request.headers.get('X-Studio')!='local':
        return {'error':'Yêu cầu không hợp lệ'},403

@app.errorhandler(Exception)
def fail(e):
    if isinstance(e,HTTPException): return {'error':e.description},e.code
    if isinstance(e,ValueError): return {'error':str(e)},400
    app.logger.exception('Processing failed')
    return {'error':'Xử lý thất bại. Kiểm tra tệp, bộ nhớ và nhật ký máy chủ.'},500

def number(key,low,high):
    v=int(request.form.get(key,'-1'))
    if not low<=v<=high: raise ValueError('Thông số ngoài phạm vi.')
    return v

def runpath():
    key=request.form.get('id','')
    if not re.fullmatch('[0-9a-f]{32}',key) or not (runs/key).is_dir():
        raise ValueError('Phiên không tồn tại. Tải lại ảnh.')
    return runs/key

def read(path):
    if not path.is_file(): raise ValueError('Chưa có kết quả. Hãy chạy bước trước.')
    im=cv.imdecode(np.fromfile(path,dtype=np.uint8),1)
    if im is None: raise ValueError('Không đọc được ảnh đã lưu.')
    return im

def save(images,**meta):
    key=uuid4().hex
    folder=runs/key
    folder.mkdir()
    for name,pic in images.items():
        ok,buf=cv.imencode('.png',pic)
        if not ok: raise OSError('PNG encoding')
        buf.tofile(folder/(name+'.png'))
    return dict(id=key,images={n:f'/runs/{key}/{n}.png' for n in images},**meta)

@app.get('/')
def home(): return app.send_static_file('index.html')

@app.get('/runs/<key>/<name>')
def asset(key,name):
    if not re.fullmatch('[0-9a-f]{32}',key) or not name.endswith('.png'):
        abort(404)
    return send_from_directory(runs,key+'/'+name)

@app.get('/collection/<name>')
def photo(name): return send_from_directory(library,name)

@app.get('/status')
def status(): return {n:models.ready(n) for n in models.files}

@app.post('/align')
def align():
    files=request.files.getlist('photos')
    if not 1<=len(files)<=3: raise ValueError('Chọn 1–3 ảnh.')
    with lock:
        out,state,info=vision.align([vision.decode(f.stream) for f in files])
        return save(out,state=state,info=info)

@app.post('/restore')
def restore():
    with lock:
        src=runpath()
        name='panorama' if (src/'panorama.png').exists() else 'reference'
        if name=='reference' and request.form.get('reference')!='yes':
            raise ValueError('Xác nhận dùng ảnh tham chiếu.')
        gt=request.files.get('clean')
        im=read(src/(name+'.png'))
        requested=request.form.get('mode','auto')
        mode=vision.choose_mode(im,requested)
        strength=number('strength',1,30)
        lift=number('lift',0,100) if 'lift' in request.form else 65
        detail=number('detail',0,100) if 'detail' in request.form else 65
        highlights=number('highlights',0,100) if 'highlights' in request.form else 0
        glare=number('glare',0,100) if 'glare' in request.form else 0
        retinex=number('retinex',0,100) if 'retinex' in request.form else 0
        if requested=='auto':
            params=vision.profile(im)
        else:
            params=dict(mode=mode,strength=strength if mode not in ('deblur','light') else 0,
                        lift=lift if mode in ('night','light') else 0,
                        glare=glare if mode in ('light','night') else 0,
                        retinex=retinex if mode in ('light','night') else 0,
                        highlights=highlights if mode=='light' else 0,detail=detail if mode=='deblur' else 0)
        out=vision.restore(im,gt=vision.decode(gt.stream) if gt else None,
                           x=number('x',0,100),y=number('y',0,100),**params)
        def brightness(pic):
            return round(float(cv.cvtColor(pic,cv.COLOR_BGR2GRAY).mean()),1)
        if 'glare' not in out:
            params['glare']=0
        return save(out,**params,before=brightness(im),after=brightness(out['restored']))

@app.post('/focus')
def focus():
    with lock:
        src=runpath()
        radius=number('radius',0,20)
        cut_raw=number('cut',0,99)
        method=request.form.get('subject','depth')
        if method not in ('depth','auto','points'):
            raise ValueError('Chế độ chọn chủ thể không hợp lệ.')
        points=None
        if method=='points':
            points=json.loads(request.form.get('points','[]'))
            subjects.validate(points)
        im=read(src/'restored.png')
        cache=src/'z.npy'
        if cache.exists(): z=np.load(cache,allow_pickle=False)
        else:
            z=models.depth(im)
            np.save(cache,z)
        cut=cut_raw/100 or models.threshold(z)
        mask=None
        if method=='auto':
            path=src/'salient.npy'
            if path.exists():
                mask=np.load(path,allow_pickle=False)
            else:
                mask=subjects.salient(im)
                np.save(path,mask)
            if not .002<(mask>.5).mean()<.98:
                method='fallback'
                mask=None
        elif method=='points':
            path=src/'embedding.npy'
            if path.exists():
                embedding=np.load(path,allow_pickle=False)
            else:
                embedding=subjects.encode(im)
                np.save(path,embedding)
            mask=subjects.segment(embedding,im.shape,points)
        return save(models.focus(im,z,radius,cut,mask),
                    method=method,cut=round(cut*100))

@app.post('/archive')
def archive():
    kind=request.form.get('kind','restored')
    if kind not in ('restored','effect'): raise ValueError('Loại ảnh không hợp lệ.')
    src=runpath()
    path=src/(kind+'.png')
    name=src.name+'_'+path.name
    with lock, closing(db()) as c,c:
        vec=models.embed(read(path))
        shutil.copyfile(path,library/name)
        c.execute('REPLACE INTO photos VALUES (?,?)',(name,vec.tobytes()))
    return {'name':name}

@app.post('/rebuild')
def rebuild():
    with lock,closing(db()) as c,c:
        c.execute('DELETE FROM photos')
        for p in library.glob('*.png'):
            c.execute('INSERT INTO photos VALUES (?,?)',(p.name,models.embed(read(p)).tobytes()))
        return {'count':c.execute('SELECT COUNT(*) FROM photos').fetchone()[0]}

@app.get('/search')
def search():
    q=request.args.get('q')
    with lock,closing(db()) as c:
        query=None if q is None else models.embed(q)
        rows=[dict(name=n,url='/collection/'+quote(n,safe=''),score=None if query is None else float(query@np.frombuffer(v,np.float32)))
              for n,v in c.execute('SELECT name,embedding FROM photos ORDER BY rowid DESC')]
    if query is not None: rows.sort(key=lambda r:-r['score'])
    return {'items':rows}

@app.get('/export')
def export():
    f=tempfile.TemporaryFile()
    with lock,zipfile.ZipFile(f,'w') as z:
        for p in library.glob('*.png'): z.write(p,p.name)
    f.seek(0)
    return send_file(f,as_attachment=True,download_name='collection.zip',mimetype='application/zip')

if __name__=='__main__':
    from waitress import serve
    serve(app,host='127.0.0.1',threads=8,port=int(os.getenv('PORT','8765')),max_request_body_size=65000000)


