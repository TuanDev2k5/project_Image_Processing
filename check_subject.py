"""Browser regression for the local server started by start.cmd."""
from playwright.sync_api import sync_playwright
from pathlib import Path

with sync_playwright() as pw:
    browser=pw.chromium.launch()
    page=browser.new_page(viewport={'width':1280,'height':920})
    page.set_default_timeout(90000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('response',lambda r:errors.append(r.url) if r.status>=400 else None)
    page.goto('http://127.0.0.1:8765')
    def click(sel):
        page.click(sel)
        page.wait_for_selector('body:not(.busy)')
        assert not page.locator('[role=alert]').is_visible(),page.inner_text('[role=alert]')
    def select(x,y):
        box=page.locator('#target').bounding_box()
        page.locator('#target').click(position=dict(x=box['width']*x,y=box['height']*y))
    page.set_input_files('#files',Path('samples/coffee.png'))
    click('#run')
    click('#next')
    assert page.input_value('#mode')=='auto'
    click('#run')
    print(page.inner_text('article .status'),flush=True)
    click('#next')
    assert page.input_value('#subject')=='auto'
    click('#run')
    assert 'IS-Net' in page.inner_text('article .status')
    page.select_option('#subject','points')
    select(.4,.4)
    select(.4,.2)
    click('#omit')
    select(.03,.03)
    assert page.locator('.pick i').count()==3
    click('#run')
    assert 'MobileSAM' in page.inner_text('article .status')
    page.evaluate('Promise.all([...document.querySelectorAll("article img")].map(i=>i.decode()))')
    Path('tmp').mkdir(exist_ok=True)
    page.screenshot(path='tmp/subject.png',full_page=True)
    click('#undo')
    assert page.locator('.pick i').count()==2
    page.select_option('#subject','depth')
    click('#run')
    assert 'Ngưỡng' in page.inner_text('article .status')
    assert not errors,errors
    browser.close()
    print('All three modes passed')

