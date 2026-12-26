import io
import cv2 as cv
import numpy as np
import pytest
import requests
import torch
from PIL import Image

import app
import fetch
import flare_model
import lighting
import models
import uformer_net
import vision
from test_studio import S, photo


@pytest.fixture
def client(tmp_path, monkeypatch):
    for name, path in [('root', tmp_path), ('runs', tmp_path / 'runs'), ('library', tmp_path / 'collection')]:
        path.mkdir(exist_ok=True)
        monkeypatch.setattr(app, name, path)
    c = app.app.test_client()
    c.environ_base['HTTP_X_STUDIO'] = 'local'
    return c


def _upload(name):
    return io.BytesIO((S / name).read_bytes()), name


def test_decode_16bit_png():
    buf = io.BytesIO()
    arr = np.full((100, 100), 32768, dtype=np.uint16)
    Image.fromarray(arr).save(buf, format='PNG')
    buf.seek(0)
    im = vision.decode(buf)
    assert im.shape == (100, 100, 3)
    assert 126 <= im.mean() <= 130


def test_align_rejects_mirror_flip():
    im = photo('boat2.jpg')
    flipped = cv.flip(im, 1)
    _, state, info = vision.align([im, flipped])
    assert state == 'rejected'
    assert 'Ảnh 2' in info


def test_restore_default_lift_not_applied_in_denoise():
    im = photo('coffee.png')
    default_res = vision.restore(im, 0, mode='denoise', highlights=50)
    explicit_res = vision.restore(im, 0, mode='denoise', lift=0, highlights=50)
    assert np.array_equal(default_res['restored'], explicit_res['restored'])
    assert default_res['restored'].mean() < im.mean()


def test_runs_blocks_npy_cache(client):
    a = client.post('/align', data={'photos': _upload('coffee.png')}).json
    r = client.post('/restore', data=dict(id=a['id'], reference='yes', strength=5, x=50, y=50)).json
    f = client.post('/focus', data=dict(id=r['id'], cut=50, radius=4)).json
    assert f['method'] == 'depth'
    assert client.get(f"/runs/{r['id']}/z.npy").status_code == 404
    assert client.get(f"/runs/{r['id']}/restored.png").status_code == 200


def test_focus_validates_before_inference(client, monkeypatch):
    a = client.post('/align', data={'photos': _upload('coffee.png')}).json
    r = client.post('/restore', data=dict(id=a['id'], reference='yes', strength=5, x=50, y=50)).json

    def fail_depth(_im):
        raise AssertionError('should not run')

    monkeypatch.setattr(models, 'depth', fail_depth)
    assert client.post('/focus', data=dict(id=r['id'], radius=99, cut=50)).status_code == 400
    assert client.post('/focus', data=dict(id=r['id'], radius=4, cut=50, subject='bogus')).status_code == 400
    assert client.post('/focus', data=dict(id=r['id'], radius=4, cut=50, subject='points', points='[]')).status_code == 400


def test_search_encodes_special_filenames(client):
    fname = 'photo #1%202.png'
    (app.library / fname).write_bytes((S / 'coffee.png').read_bytes())
    assert client.post('/rebuild').json['count'] == 1
    items = client.get('/search').json['items']
    assert len(items) == 1
    assert items[0]['url'] == '/collection/photo%20%231%25202.png'
    res = client.get(items[0]['url'])
    assert res.status_code == 200
    assert res.data.startswith(b'\x89PNG')


def test_fetch_valid_dir_and_cleanup(tmp_path, monkeypatch):
    assert fetch.valid(tmp_path, '0' * 64) is False
    monkeypatch.setattr(fetch, 'ROOT', tmp_path)

    class _BadResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            return None

        def iter_content(self, _chunk_size):
            yield b'corrupt-data'

    monkeypatch.setattr(requests, 'get', lambda *args, **kwargs: _BadResponse())
    with pytest.raises(RuntimeError):
        fetch.download('vision.onnx')
    assert list(tmp_path.glob('*.part')) == []


def test_lighting_small_extreme_aspect():
    im = np.zeros((1000, 1, 3), np.uint8)
    out = lighting.small(im)
    assert out.shape == (512, 1, 3)


def test_uformer_output_proj_act_layer():
    proj = uformer_net.OutputProj(16, 3, act_layer=torch.nn.ReLU)
    x = torch.randn(1, 64, 16)
    y = proj(x)
    assert y.shape == (1, 3, 8, 8)
    assert float(y.min()) >= 0.0


def test_flare_model_clipping(monkeypatch):
    def fake_infer_tile(_bgr):
        tile = np.full((flare_model.SIZE, flare_model.SIZE, 6), 0.5, dtype=np.float32)
        tile[:10, :, :3] = -0.01
        tile[10:20, :, :3] = 1.01
        tile[:10, :, 3:] = -0.01
        tile[10:20, :, 3:] = 1.01
        return tile

    monkeypatch.setattr(flare_model, 'infer_tile', fake_infer_tile)
    im = np.full((flare_model.SIZE, flare_model.SIZE, 3), 128, dtype=np.uint8)
    rec, flare = flare_model.predict(im)
    assert flare[:10].max() == 0
    assert flare[10:20].min() == 255
    assert np.isfinite(rec).all() and rec.dtype == np.uint8


def test_baseline_not_identity_when_glare_only():
    im = photo('leuvenB.jpg')
    out = vision.restore(im, 12, mode='denoise', lift=0, highlights=0, glare=50)
    assert not np.array_equal(out['gaussian'], im)


def test_profile_detects_bilinear_warped_noise():
    rng = np.random.default_rng(0)
    im = photo('coffee.png')
    noisy = np.uint8(np.clip(im.astype(np.float32) + rng.normal(0, 20, im.shape), 0, 255))
    h, w = noisy.shape[:2]
    M = np.float32([[1, 0, 0.5], [0, 1, 0.5]])
    warped = cv.warpAffine(noisy, M, (w, h), flags=cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT)
    assert vision.profile(warped)['strength'] >= 10
    assert vision.profile(im)['strength'] == 0


def test_broad_field_rejects_bright_daytime_scene():
    im = np.full((300, 300, 3), 143, dtype=np.uint8)  # median ~ 0.56
    cv.circle(im, (150, 150), 25, (210, 210, 210), -1)
    cv.circle(im, (150, 150), 8, (255, 255, 255), -1)
    assert lighting.detect(im)[1] == 0
