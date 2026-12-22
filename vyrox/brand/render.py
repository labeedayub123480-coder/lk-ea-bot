import asyncio, pathlib
from playwright.async_api import async_playwright
D=pathlib.Path(__file__).parent; MARK=(D/'mark.svg').read_text()
CSS="""*{margin:0;box-sizing:border-box}body{font-family:'Inter Display','Inter',sans-serif}
.bg{background:radial-gradient(ellipse at 50% 45%,#0b2a5c 0%,#050b18 55%,#000 100%);position:relative;overflow:hidden}
.stars{position:absolute;inset:0;background-image:radial-gradient(1.2px 1.2px at 10% 20%,#fff,transparent),radial-gradient(1px 1px at 30% 70%,#cfe9ff,transparent),radial-gradient(1.5px 1.5px at 75% 30%,#fff,transparent),radial-gradient(1px 1px at 90% 80%,#9fd4ff,transparent),radial-gradient(1px 1px at 55% 12%,#fff,transparent),radial-gradient(1.3px 1.3px at 20% 88%,#fff,transparent),radial-gradient(1px 1px at 65% 60%,#bfe2ff,transparent),radial-gradient(1px 1px at 42% 40%,#fff,transparent);background-size:340px 340px;opacity:.7}
.word{font-weight:900;color:#fff;letter-spacing:.18em;background:linear-gradient(180deg,#fff 30%,#a9b6c9);-webkit-background-clip:text;color:transparent;filter:drop-shadow(0 0 18px rgba(30,144,255,.55))}
.tag{font-weight:600;color:#5cc8ff;letter-spacing:.42em}
.line{height:2px;background:linear-gradient(90deg,transparent,#1E90FF,transparent)}"""
PAGES={
'logo_mark.png':(1024,1024,True,f"<div style='width:1024px;height:1024px;display:grid;place-items:center'><div style='width:900px'>{MARK}</div></div>"),
'profile_800.png':(800,800,False,f"<div class='bg' style='width:800px;height:800px;display:grid;place-items:center'><div class='stars'></div><div style='width:560px;position:relative'>{MARK}</div></div>"),
'logo_full.png':(2000,700,True,f"<div style='width:2000px;height:700px;display:flex;align-items:center;justify-content:center;gap:50px'><div style='width:520px'>{MARK}</div><div><div class='word' style='font-size:230px;line-height:1'>VYROX</div><div class='tag' style='font-size:44px;margin-top:22px;padding-left:10px'>DISCOVER BEYOND LIMITS</div></div></div>"),
'banner_2560x1440.png':(2560,1440,False,f"""<div class='bg' style='width:2560px;height:1440px'><div class='stars'></div>
<div style='position:absolute;left:-200px;right:-200px;top:690px' class='line'></div>
<div style='position:absolute;left:0;right:0;top:509px;height:423px;display:flex;align-items:center;justify-content:center;gap:40px'>
<div style='width:300px'>{MARK}</div><div><div class='word' style='font-size:170px;line-height:1'>VYROX</div><div class='tag' style='font-size:34px;margin-top:16px;padding-left:8px'>DISCOVER BEYOND LIMITS</div></div></div>
<div style='position:absolute;left:0;right:0;top:1010px;text-align:center;color:#c8d3e3;font:600 40px Inter;letter-spacing:.12em'>SPACE · SCIENCE · FUTURE TECHNOLOGY</div></div>"""),
'thumbnail_template_1280x720.png':(1280,720,False,f"""<div class='bg' style='width:1280px;height:720px'><div class='stars'></div>
<div style='position:absolute;inset:0;background:linear-gradient(90deg,rgba(0,0,0,.85) 0%,rgba(0,0,0,.2) 60%,transparent)'></div>
<div style='position:absolute;left:60px;top:150px;width:760px'><div style='display:inline-block;background:#1E90FF;color:#fff;font:800 30px Inter;padding:8px 18px;letter-spacing:.08em'>NEW DISCOVERY</div>
<div style='font:900 112px/0.95 "Inter Display";color:#fff;margin-top:22px;text-transform:uppercase'>Title Goes <span style='color:#5cc8ff'>Here</span></div></div>
<div style='position:absolute;right:30px;bottom:24px;width:110px;opacity:.95'>{MARK}</div>
<div style='position:absolute;left:0;right:0;bottom:0;height:10px;background:linear-gradient(90deg,#0B3DFF,#5cc8ff,#C0C8D4)'></div></div>"""),
'end_card_1920x1080.png':(1920,1080,False,f"""<div class='bg' style='width:1920px;height:1080px'><div class='stars'></div>
<div style='position:absolute;left:0;right:0;top:120px;display:flex;align-items:center;justify-content:center;gap:30px'><div style='width:150px'>{MARK}</div><div class='word' style='font-size:110px'>VYROX</div></div>
<div style='position:absolute;left:0;right:0;top:300px;text-align:center;color:#c8d3e3;font:600 44px Inter;letter-spacing:.06em'>Subscribe &amp; keep discovering</div>
<div style='position:absolute;left:250px;top:480px;width:640px;height:360px;border:3px solid rgba(92,200,255,.5);border-radius:14px'></div>
<div style='position:absolute;right:250px;top:480px;width:640px;height:360px;border:3px solid rgba(92,200,255,.5);border-radius:14px'></div>
<div class='tag' style='position:absolute;left:0;right:0;bottom:80px;text-align:center;font-size:34px'>DISCOVER BEYOND LIMITS</div></div>"""),
}
async def main():
  async with async_playwright() as p:
    b=await p.chromium.launch(executable_path='/opt/pw-browsers/chromium')
    for name,(w,h,tr,body) in PAGES.items():
      pg=await b.new_page(viewport={'width':w,'height':h})
      await pg.set_content(f"<html><head><style>{CSS}</style></head><body style='background:{'transparent' if tr else '#000'}'>{body}</body></html>")
      await pg.wait_for_timeout(300)
      await pg.screenshot(path=str(D/name),omit_background=tr)
    await b.close()
asyncio.run(main())
