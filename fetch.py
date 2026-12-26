from pathlib import Path
import hashlib, requests

ROOT = Path(__file__).resolve().parent / "weights"
clip = 'Xenova/clip-vit-base-patch32/resolve/6b7c523703ae26e39be4b03774966f8571c7f523/'
depth = 'onnx-community/depth-anything-v2-small/resolve/4472b7362082ad9968fee890ca0f1e5aca36b93d/'
files = {
    'depth.onnx': (depth+'onnx/model.onnx','afb6a5c28f3b6bf1618c6e43f02073ef9dfdc70e937502d51603e57b0a1df10c'),
    'vision.onnx': (clip+'onnx/vision_model_quantized.onnx','583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299'),
    'text.onnx': (clip+'onnx/text_model_quantized.onnx','73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a'),
    'tokenizer.json': (clip+'tokenizer.json','bc1f77d20440541dd073ebae6f6c401087c7d34e')
}

def valid(path, digest):
    if not path.exists(): return False
    with path.open('rb') as f:
        if len(digest)==40:
            data=f.read()
            return hashlib.sha1(b'blob %d\0'%len(data)+data).hexdigest()==digest
        return hashlib.file_digest(f,'sha256').hexdigest()==digest

def download(name):
    url,digest=files[name]
    path=ROOT/name
    if valid(path,digest): return
    tmp=path.with_suffix('.part')
    for suffix in ['', '?download=true']:
        try:
            with requests.get('https://huggingface.co/'+url+suffix, stream=True,timeout=90) as r:
                r.raise_for_status()
                with tmp.open('wb') as f:
                    for block in r.iter_content(1048576): f.write(block)
            if not valid(tmp,digest): raise ValueError('checksum')
            tmp.replace(path)
            print(name,'verified')
            return
        except Exception as e: print(name,type(e).__name__,getattr(getattr(e,'response',None),'status_code',None))
    raise RuntimeError(name)

if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    ROOT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool: list(pool.map(download,files))
