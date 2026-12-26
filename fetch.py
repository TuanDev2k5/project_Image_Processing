from pathlib import Path
import hashlib, requests, zipfile

ROOT = Path(__file__).resolve().parent / "weights"
clip = 'Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/'
depth = 'onnx-community/depth-anything-v2-small/resolve/4472b7362082ad9968fee890ca0f1e5aca36b93d/'
sam = 'Acly/MobileSAM/resolve/0d3b403339b4674a82493d5e97964dd78089ddc8/'
isnet = 'x-Liola-x/isnet-general-use-onnx/resolve/362ef325895d0d088b979de093494da7e6f17047/'
# S-Lab Flare7K++ release, June 2023, non-commercial use (LICENSE-Flare7K).
files = {
    'flarepp.pth': ('https://drive.usercontent.google.com/download?id=17AX9BJ-GS0in9Ey7vw3BVPISm67Rpzho&export=download&confirm=t','75f0fc77ab43703c7a9c7876621f8a651d6ce3a0cfb7c6e2377b3c8e2331b0e2'),
    'subject.onnx': (isnet+'isnet-general-use.onnx','4c56bbc21588459dda11efba5a4a8ee163969da109ae170fb1988c1c2ea4a90a'),
    'encoder.onnx': (sam+'mobile_sam_image_encoder.onnx','580f5fb648ea1062c0aabc26217aed56921985f03f0cbbd852bba81d760cc749'),
    'decoder.onnx': (sam+'sam_mask_decoder_multi.onnx','8976b90a87ba50a6a72217a5ff994f7d25ce16f2229fcc1ed259e1294c622ffe'),
    'depth.onnx': (depth+'onnx/model.onnx','afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c'),
    'vision.onnx': (clip+'onnx/vision_model_quantized.onnx','583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299'),
    'text.onnx': (clip+'onnx/text_model_quantized.onnx','73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a'),
    'tokenizer.json': (clip+'tokenizer.json','bc1f77d20440541dd073ebae6f6c401087c7d34e')
}

def valid(path, digest):
    if not path.is_file(): return False
    with path.open('rb') as f:
        if len(digest)==40:
            data=f.read()
            return hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()==digest
        return hashlib.file_digest(f,'sha256').hexdigest()==digest

def download(name):
    url,digest=files[name]
    path=ROOT/name
    if valid(path,digest): return
    tmp=path.with_name(path.name+'.part')
    archive=name=='flarepp.pth'
    target=path.with_name(path.name+'.zip.part') if archive else tmp
    url=url if archive else 'https://huggingface.co/'+url
    for suffix in (['','&confirm=1'] if archive else ['', '?download=true']):
        try:
            with requests.get(url+suffix, stream=True,timeout=90) as r:
                r.raise_for_status()
                with target.open('wb') as f:
                    for block in r.iter_content(1048576): f.write(block)
            if archive:
                with zipfile.ZipFile(target) as z:
                    if z.getinfo('net_g_last.pth').file_size!=82605273:
                        raise ValueError('Unexpected checkpoint size')
                    tmp.write_bytes(z.read('net_g_last.pth'))
                target.unlink()
            if not valid(tmp,digest): raise ValueError('checksum')
            tmp.replace(path)
            print(name,'verified')
            return
        except Exception as e:
            target.unlink(missing_ok=True)
            tmp.unlink(missing_ok=True)
            print(name,type(e).__name__,getattr(getattr(e,'response',None),'status_code',None))
    raise RuntimeError(name)

if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    ROOT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool: list(pool.map(download,files))
