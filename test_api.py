import io,zipfile,hashlib
import pytest
import models,app
from test_studio import S,photo
import vision
import numpy as np

@pytest.fixture
def client(tmp_path,monkeypatch):
    for name,path in [('root',tmp_path),('runs',tmp_path/'runs'),('library',tmp_path/'collection')]:
        path.mkdir(exist_ok=True)
        monkeypatch.setattr(app,name,path)
    c=app.app.test_client()
    c.environ_base['HTTP_X_STUDIO']='local'
    return c

def test_models():
    assert all(models.ready(n) for n in models.files)
    assert models.embed('a cat').shape==(512,)
    with pytest.raises(ValueError): models.embed('cat '*200)

def test_missing_model(tmp_path,monkeypatch):
    monkeypatch.setattr(models,'ROOT',tmp_path)
    models.ready.cache_clear()
    models.session.cache_clear()
    with pytest.raises(ValueError,match='model'): models.session('vision')
    models.ready.cache_clear()

def test_focus():
    im=photo('chelsea.png')
    z=models.depth(im)
    assert z.shape==im.shape[:2] and z.max()>.9 and z.min()<.1
    zero=models.focus(im,z,0,.5)
    a=models.focus(im,z,4,.5)
    assert np.array_equal(im,zero['effect'])
    assert not np.array_equal(im,a['effect'])
    assert not np.array_equal(a['effect'],models.focus(im,z,13,.5)['effect'])
    assert ((a['mask']>0)&(a['mask']<255)).any()
    assert not np.array_equal(a['edge'],im)

@pytest.mark.parametrize('name',['0001_18.png','leuvenB.jpg','text_motion.jpg','hubble_deep_field.jpg'])
def test_real(name):
    im=photo(name)
    r=vision.restore(im,7)
    assert r['crop_original'].shape==r['crop_restored'].shape
    assert r['restored'].shape==im.shape and not np.array_equal(r['restored'],r['gaussian'])
    assert 'error_original' not in r

def test_invalid(client):
    assert client.get('/search?q=%20').status_code==400
    assert client.post('/align').status_code==400
    assert client.post('/align',data={'photos':(io.BytesIO(b'broken'),'bad.png')}).status_code==400
    assert client.post('/align',data={'photos':[upload('coffee.png') for _ in range(4)]}).status_code==400
    assert client.post('/focus',data={'id':'../'}).status_code==400
    assert client.post('/restore',data={'id':'a'*32}).status_code==400
    assert client.post('/archive',data={'kind':'../'}).status_code==400
    assert client.post('/rebuild',headers={'X-Studio':'no'}).status_code==403

def upload(n):return io.BytesIO((S/n).read_bytes()),n

def test_fallback(client):
    a=client.post('/align',data={'photos':[upload('coffee.png'),upload('chelsea.png')]}).json
    assert a['state']=='rejected'
    args=dict(id=a['id'],strength=5,x=40,y=60)
    assert client.post('/restore',data=args).status_code==400
    args['reference']='yes'
    assert client.post('/restore',data=dict(args,clean=upload('chelsea.png'))).status_code==400
    assert client.post('/restore',data=dict(args,strength=31)).status_code==400
    assert client.post('/restore',data=args).status_code==200

def test_api(client):
    assert all(client.get('/status').json.values())
    expected={}
    for n,q in [('coffee.png','a cup of coffee'),('astronaut.png','a woman in a space suit'),('chelsea.png','a close up photo of a cat')]:
        a=client.post('/align',data={'photos':upload(n)}).json
        r=client.post('/restore',data=dict(id=a['id'],reference='yes',strength=7,x=50,y=50)).json
        assert client.get(r['images']['restored']).data.startswith(b'\x89PNG')
        expected[q]=client.post('/archive',data={'id':r['id']}).json['name']
    for q,name in expected.items():
        rows=client.get('/search',query_string={'q':q}).json['items']
        print(q,round(rows[0]['score'],4))
        assert rows[0]['name']==name and len(rows)==3
    f=client.post('/focus',data=dict(id=r['id'],cut=50,radius=7)).json
    assert client.post('/archive',data={'id':f['id'],'kind':'effect'}).status_code==200
    with zipfile.ZipFile(io.BytesIO(client.get('/export').data)) as z:
        assert len(z.namelist())==4
        saved={p:hashlib.sha256(z.read(p)).digest() for p in z.namelist()}
    (app.root/'index.db').unlink()
    assert not client.get('/search').json['items']
    assert client.post('/rebuild').json['count']==4
    assert client.get('/search?q=a+cup+of+coffee').json['items'][0]['name']==expected['a cup of coffee']
    assert all(hashlib.sha256((app.library/p).read_bytes()).digest()==v for p,v in saved.items())


def test_dark_scene(client):
    a=client.post('/align',data={'photos':upload('leuvenB.jpg')}).json
    args=dict(id=a['id'],reference='yes',strength=7,x=50,y=50)
    r=client.post('/restore',data=args).json
    assert r['mode']=='night'
    assert r['after']>r['before']+8
    assert client.post('/restore',data=dict(args,mode='night',lift=101)).status_code==400
    plain=client.post('/restore',data=dict(args,mode='denoise')).json
    assert plain['mode']=='denoise' and abs(plain['before']-plain['after'])<4

def test_auto_independent_of_filename(client):
    results=[]
    for name in ['renamed.png','night_blur_noise.jpg']:
        a=client.post('/align',data={'photos':(upload('text_motion.jpg')[0],name)}).json
        r=client.post('/restore',data=dict(id=a['id'],reference='yes',strength=7,x=50,y=50)).json
        assert r['detail']>0
        results.append(client.get(r['images']['restored']).data)
    assert results[0]==results[1]

def test_adaptive_levels():
    assert vision.profile(photo('0001_18.png'))['strength']>vision.profile(photo('coffee.png'))['strength']
    assert vision.profile(photo('leuvenB.jpg'))['lift']>vision.profile(photo('coffee.png'))['lift']
    z=models.depth(photo('chelsea.png'))
    t=models.threshold(z)
    assert 0<t<1 and .05<(z>t).mean()<.95

@pytest.mark.parametrize('vertical',[False,True])
def test_click_geometry(vertical):
    import subjects
    im=photo('coffee.png')
    if vertical: im=np.ascontiguousarray(np.rot90(im))
    im=vision.cv.resize(im,(287,431) if vertical else (513,335))
    h,w=im.shape[:2]
    points=[[.4,.6 if vertical else .4,1],[.02,.02,0]]
    mask=subjects.segment(subjects.encode(im),im.shape,points)
    assert mask.shape==(h,w)
    assert mask[int(points[0][1]*h),int(.4*w)]>.5 and mask[int(.02*h),int(.02*w)]<.5
    with pytest.raises(ValueError): subjects.validate([[1.1,0,1]])

def test_subject_identity():
    import subjects
    im=photo('coffee.png')
    mask=subjects.salient(im)
    assert mask[160,245]>.9 and mask[6,6]<.1
    f=models.focus(im,models.depth(im),10,.5,mask)
    assert np.array_equal(im[160,245],f['effect'][160,245])
    assert np.any(im[f['mask']==0]!=f['effect'][f['mask']==0])

def test_light_controls(client):
    a=client.post('/align',data={'photos':upload('coffee.png')}).json
    args=dict(id=a['id'],mode='light',reference='yes',strength=7,x=50,y=50,lift=0,highlights=80)
    dark=client.post('/restore',data=args).json
    bright=client.post('/restore',data=dict(args,lift=60,highlights=0)).json
    assert dark['after']<dark['before']<bright['after']
    assert client.post('/restore',data=dict(args,highlights=101)).status_code==400
