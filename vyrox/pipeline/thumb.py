import asyncio, base64, pathlib
from playwright.async_api import async_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent
def make(script,imgs,out,short=False):
    img=script.get('thumb_image'); src=None
    cand=[p for p in imgs]
    p=cand[script.get('thumb_index',0)%len(cand)] if cand else None
    if p: src='data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode()
    mark=(ROOT/'brand'/'mark.svg').read_text()
    l1,l2=script['thumbnail_text']
    W,H=1280,720
    html=f"""<html><body style='margin:0'><div style='width:{W}px;height:{H}px;position:relative;overflow:hidden;background:#000;font-family:"Inter Display",Inter'>
<img src='{src}' style='position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:saturate(1.25) contrast(1.1)'>
<div style='position:absolute;inset:0;background:linear-gradient(90deg,rgba(0,0,0,.92) 0%,rgba(0,0,0,.55) 48%,rgba(0,0,0,0) 75%)'></div>
<div style='position:absolute;left:56px;top:0;bottom:0;width:720px;display:flex;flex-direction:column;justify-content:center'>
<div style='font:900 118px/0.92 "Inter Display";color:#fff;text-transform:uppercase;text-shadow:0 6px 30px rgba(0,0,0,.8)'>{l1}</div>
<div style='font:900 118px/0.92 "Inter Display";color:#4FC3FF;text-transform:uppercase;text-shadow:0 0 30px rgba(30,144,255,.6)'>{l2}</div></div>
<div style='position:absolute;right:26px;top:22px;width:96px'>{mark}</div>
<div style='position:absolute;left:0;right:0;bottom:0;height:10px;background:linear-gradient(90deg,#0B3DFF,#5cc8ff,#C0C8D4)'></div></div></body></html>"""
    async def r():
        async with async_playwright() as pw:
            b=await pw.chromium.launch(executable_path='/opt/pw-browsers/chromium')
            pg=await b.new_page(viewport={'width':W,'height':H}); await pg.set_content(html); await pg.wait_for_timeout(400)
            await pg.screenshot(path=str(out),type='jpeg',quality=92); await b.close()
    asyncio.run(r())
