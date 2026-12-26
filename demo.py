"""Real HTTP, isolated collection, no browser mocks."""
import os, subprocess,sys,time,requests,psutil,zipfile,tempfile,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
from contextlib import contextmanager
from PIL import Image
E=Path('evidence')
E.mkdir(exist_ok=True)
url='http://127.0.0.1:18765'
errors=[]
@contextmanager
def server(data):
    with open(E/'server.log','a',encoding='utf8') as log:
        p=subprocess.Popen([sys.executable,'-X','utf8','app.py'],env=dict(os.environ,PORT='18765',STUDIO_DATA=data),stdout=log,stderr=log)
        try:
            for _ in range(60):
                if p.poll() is not None: raise RuntimeError('See server.log')
                try:
                    if requests.get(url+'/status',timeout=5).ok: break
                except requests.ConnectionError: time.sleep(.25)
            else: raise TimeoutError()
            yield
            procs=[psutil.Process(p.pid)]+psutil.Process(p.pid).children(recursive=True)
            print('Server PIDs and peak MiB',[(proc.pid, round(proc.memory_info().peak_wset/2**20)) for proc in procs])
        finally:
            for child in psutil.Process(p.pid).children(recursive=True): child.terminate()
            if p.poll() is None: p.terminate()
            p.wait()
            time.sleep(.5)
            try: requests.get(url,timeout=1)
            except requests.ConnectionError: pass
            else: raise AssertionError('Server still responding')

def shot(name):
    page.locator('article img').first.wait_for()
    page.evaluate('Promise.all([...document.images].filter(i=>i.src).map(i=>i.decode()))')
    page.screenshot(path=E/(name+'.png'),full_page=True)
    print(name,page.locator('article').inner_text()[:135],flush=True)
    page.wait_for_timeout(900)

def click(sel):
    page.locator(sel).click()
    page.wait_for_selector('body:not(.busy)')
    if page.locator('[role=alert]').is_visible(): raise AssertionError(page.locator('[role=alert]').inner_text())

def upload(*names):
    click('nav button:first-child')
    page.set_input_files('#files',[Path('samples')/n for n in names])
    click('#run')

def slider(id,n):
    page.locator('#'+id).evaluate('(e,n)=>{e.value=n;e.dispatchEvent(new Event("input",{bubbles:true}))}',n)

def query(text):
    page.fill('#query',text)
    click('#run')
    return page.locator('article img').first.get_attribute('src')

def watch():
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text) if m.type=='error' and '400' not in m.text else None)
    page.on('requestfailed',lambda r:errors.append((r.url,r.failure)) if 'ERR_ABORTED' not in str(r.failure) else None)
    page.on('response',lambda r:errors.append((r.url,r.status)) if r.status>=400 and not (r.status==400 and r.url.endswith('/search?q=')) else None)
    page.goto(url)
    page.set_default_timeout(60000)

with tempfile.TemporaryDirectory() as d,sync_playwright() as pw:
    browser=pw.chromium.launch()
    size={'width':1440,'height':960}
    with server(d):
        page=browser.new_page(viewport=size)
        watch()
        for n in ['coffee.png','chelsea.png','astronaut.png']:
            upload(n)
            click('#next')
            click('#run')
            click('#next')
            click('#run')
            click('#next')
        page.close()
        ctx=browser.new_context(viewport=size,record_video_dir=d,record_video_size=size)
        page=ctx.new_page()
        watch()
        shot('home')
        upload('boat2.jpg','boat1.jpg')
        assert 'accepted' in page.inner_text('aside')
        shot('alignment')
        page.mouse.wheel(0,780)
        page.wait_for_timeout(1400)
        page.mouse.wheel(0,-780)
        page.wait_for_timeout(600)
        click('#next')
        slider('strength',5)
        click('#run')
        shot('restore')
        click('#next')
        slider('cut',17); slider('radius',3)
        click('#run')
        shot('depth')
        slider('radius',14)
        click('#run')
        shot('focus')
        page.mouse.wheel(0,470)
        page.wait_for_timeout(1500)
        with page.expect_download() as download: click('article a >> nth=0')
        download.value.save_as(E/'effect.png')
        Image.open(E/'effect.png').verify()
        click('#next')
        boat=page.locator('article img').first.get_attribute('src')
        q='boats in a harbor by the water'
        hit=query(q)
        shot('search')
        assert hit==boat,(boat,hit)
        with page.expect_download() as download: click('a[href="/export"]')
        download.value.save_as(Path(d)/'test.zip')
        with zipfile.ZipFile(Path(d)/'test.zip') as z: assert len(z.namelist())==4 and z.testzip() is None
        page.fill('#query','')
        page.click('#run')
        page.wait_for_selector('[role=alert]')
        shot('empty')
        upload('coffee.png','chelsea.png')
        assert 'rejected' in page.inner_text('aside')
        shot('rejected')
        click('#next')
        click('#run')
        assert page.locator('article img').count()==6
        video=page.video
        ctx.close()
        video.save_as(E/'demo.webm')
    with server(d):
        page=browser.new_page(viewport={'width':390,'height':844})
        watch()
        click('#library')
        assert query(q)==boat
        click('#rebuild')
        assert query(q)==boat
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        shot('mobile')
        print('Restart and rebuild OK')
        browser.close()
    print('Browser errors',errors)
    assert not errors



