"""VYROX production: script JSON -> narrated, edited video + subtitles + thumbnail + metadata."""
import json, re, sys, subprocess, pathlib, hashlib, random, asyncio, shutil
import numpy as np, soundfile as sf, requests
from kokoro_onnx import Kokoro
import music
ROOT=pathlib.Path(__file__).resolve().parent.parent
BRAND=ROOT/'brand'; MODELS=ROOT/'models'
VOICE='am_michael'; SR=24000
BAD=re.compile(r'©|copyright|getty|all rights reserved|courtesy of',re.I)

def sh(*a): subprocess.run(a,check=True,capture_output=True)

def sentences(txt): return [s.strip() for s in re.split(r'(?<=[.!?۔؟])\s+',txt.strip()) if s.strip()]

UR_VOICE='ur-PK-AsadNeural'
def edge_tts(text,work,i,rate='-4%'):
    import os
    mp3=work/f"s{i:04}.mp3"; wav=work/f"s{i:04}.wav"
    cmd=['edge-tts','--voice',UR_VOICE,f'--rate={rate}','--text',text,'--write-media',str(mp3)]
    px=os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
    if px: cmd[1:1]=['--proxy',px]
    env=dict(os.environ)
    if os.path.exists('/root/.ccr/ca-bundle.crt'): env['SSL_CERT_FILE']='/root/.ccr/ca-bundle.crt'
    for _ in range(4):
        r=subprocess.run([str(pathlib.Path(sys.executable).parent/'edge-tts')]+cmd[1:],capture_output=True,env=env)
        if r.returncode==0 and mp3.exists() and mp3.stat().st_size>1000: break
    else: raise RuntimeError('edge-tts failed: '+r.stderr.decode()[-300:])
    sh('ffmpeg','-y','-v','error','-i',str(mp3),'-ar',str(SR),'-ac','1',str(wav))
    a,_=sf.read(str(wav),dtype='float32'); return a

def tts(script,work):
    ur=script.get('lang')=='ur'
    k=None if ur else Kokoro(str(MODELS/'kokoro-v1.0.onnx'),str(MODELS/'voices-v1.0.bin'))
    audio=[]; subs=[]; segtimes=[]; t=0.0; n=0
    for seg in script['segments']:
        st=t
        for s in sentences(seg['text']):
            if ur: a=edge_tts(s,work,n,script.get('rate','-4%')); n+=1
            else: a,sr=k.create(s,voice=VOICE,speed=script.get('speed',1.0),lang='en-us')
            gap=np.zeros(int(SR*0.28),dtype=np.float32)
            subs.append((t,t+len(a)/SR,s)); audio+= [a,gap]; t+=len(a)/SR+0.28
        audio.append(np.zeros(int(SR*0.4),dtype=np.float32)); t+=0.4
        segtimes.append((st,t))
    wav=np.concatenate(audio); sf.write(work/'voice.wav',wav,SR)
    return t,subs,segtimes

def srt(subs,path,offset=0.0,short=False):
    def ts(x): h=int(x//3600);m=int(x%3600//60);s=x%60;return f"{h:02}:{m:02}:{int(s):02},{int((s%1)*1000):03}"
    out=[];i=1
    for a,b,txt in subs:
        words=txt.split(); n=4 if short else 12
        chunks=[' '.join(words[j:j+n]) for j in range(0,len(words),n)]
        dur=(b-a)/len(chunks)
        for c,ch in enumerate(chunks):
            out.append(f"{i}\n{ts(offset+a+c*dur)} --> {ts(offset+a+(c+1)*dur)}\n{ch}\n"); i+=1
    path.write_text('\n'.join(out))

def nasa_images(query,n,used,work):
    got=[]
    for page in (1,2):
        r=requests.get('https://images-api.nasa.gov/search',params={'q':query,'media_type':'image','page':page},timeout=30).json()
        for it in r['collection']['items']:
            d=it['data'][0]; nid=d['nasa_id']
            if nid in used or BAD.search(json.dumps(d)): continue
            words=[w.lower() for w in query.split() if len(w)>3]
            hay=(d.get('title','')+' '+' '.join(d.get('keywords',[]))).lower()
            if words and not all(w in hay for w in words): continue
            href=it['links'][0]['href'].replace('~thumb','~large').replace('~small','~large').replace('~medium','~large')
            p=work/f"img_{hashlib.md5(nid.encode()).hexdigest()[:10]}.jpg"
            try:
                b=requests.get(href,timeout=60)
                if b.status_code!=200: b=requests.get(it['links'][0]['href'],timeout=60)
                p.write_bytes(b.content)
                w,h=map(int,subprocess.run(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=width,height','-of','csv=p=0',str(p)],capture_output=True,text=True).stdout.strip().split(','))
                if w<640 or h<400: continue
            except Exception: continue
            used.add(nid); got.append((p,d.get('title',''),d.get('center','NASA')))
            if len(got)>=n: return got
    return got

def clip(img,dur,out,W,H,i):
    # slow cinematic pan/zoom, alternating direction
    sw,shh=(int(W*1.25),int(H*1.25))
    mx=['(iw-ow)*t/{d}','(iw-ow)*(1-t/{d})','(iw-ow)/2','(iw-ow)/2'][i%4].format(d=dur)
    my=['(ih-oh)/2','(ih-oh)/2','(ih-oh)*t/{d}','(ih-oh)*(1-t/{d})'][i%4].format(d=dur)
    vf=(f"scale={sw}:{shh}:force_original_aspect_ratio=increase,crop={sw}:{shh},"
        f"crop={W}:{H}:x='{mx}':y='{my}',eq=contrast=1.05:saturation=1.1,fade=in:st=0:d=0.5,fade=out:st={dur-0.5}:d=0.5,format=yuv420p")
    sh('ffmpeg','-y','-v','error','-loop','1','-t',f'{dur:.2f}','-i',str(img),'-vf',vf,'-r','30','-c:v','libx264','-preset','veryfast','-crf','20',str(out))

def produce(script_path,kind):
    script=json.loads(pathlib.Path(script_path).read_text())
    short=kind=='short'; W,H=(1080,1920) if short else (1920,1080)
    work=ROOT/'output'/f"{script['slug']}_{kind}"; shutil.rmtree(work,ignore_errors=True); work.mkdir(parents=True)
    total,subs,segtimes=tts(script,work)
    used=set(); clips=[]; credits=set(); n=0; order=[]
    for seg,(a,b) in zip(script['segments'],segtimes):
        dur=b-a; per=4.0 if short else 7.0; k=max(1,round(dur/per))
        imgs=nasa_images(seg['query'],k,used,work) or nasa_images(script['fallback_query'],k,used,work)
        for j,(img,title,center) in enumerate(imgs):
            order.append((img,title))
            d=dur/len(imgs); out=work/f"c{n:03}.mp4"; clip(img,d,out,W,H,n); clips.append(out); n+=1
            credits.add(f"{title} — {center or 'NASA'}")
    (work/'list.txt').write_text(''.join(f"file '{c}'\n" for c in clips))
    sh('ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',str(work/'list.txt'),'-c','copy',str(work/'body.mp4'))
    music.make(str(work/'music.wav'),total+1,seed=int(hashlib.md5(script['slug'].encode()).hexdigest(),16)%999)
    srt(subs,work/'subs.srt',short=short)
    ur=script.get('lang')=='ur'
    if ur:
        style=("FontName=Noto Nastaliq Urdu,Bold=1,FontSize=%d,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=0,Alignment=2,MarginV=%d"%((16,110) if short else (22,50)))
    else: style=("FontName=Inter,Bold=1,FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Shadow=0,Alignment=2,MarginV=80"
           if short else "FontName=Inter,FontSize=18,PrimaryColour=&H00FFFFFF,BackColour=&H80000000,BorderStyle=4,Outline=0,Alignment=2,MarginV=40")
    vf=f"subtitles={work/'subs.srt'}:fontsdir={ROOT/'fonts'}:force_style='{style}'" if (short and not ur) else "null"
    wm=BRAND/'watermark_150.png'
    sh('ffmpeg','-y','-v','error','-i',str(work/'body.mp4'),'-i',str(work/'voice.wav'),'-i',str(work/'music.wav'),'-i',str(wm),
       '-filter_complex',f"[0]{vf}[s];[3]scale=90:90,format=rgba,colorchannelmixer=aa=0.6[w];[s][w]overlay=W-w-30:30[v];"
       f"[1]aresample=44100,volume=1.6,asplit[vo][vo2];[2]volume=0.18[m];[m][vo2]sidechaincompress=threshold=0.05:ratio=6:release=400[md];[vo][md]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]",
       '-map','[v]','-map','[a]','-t',f'{total:.2f}','-c:v','libx264','-preset','medium','-crf','19','-c:a','aac','-b:a','192k','-ar','44100',str(work/'main.mp4'))
    final=work/'final.mp4'
    if short:
        shutil.copy(work/'main.mp4',final)
    else:
        (work/'cat.txt').write_text(f"file '{BRAND/'intro_1080p.mp4'}'\nfile '{work/'main.mp4'}'\nfile '{BRAND/'outro_end_screen_1080p.mp4'}'\n")
        sh('ffmpeg','-y','-v','error','-f','concat','-safe','0','-i',str(work/'cat.txt'),'-vf','fps=30,format=yuv420p','-c:v','libx264','-preset','medium','-crf','19','-c:a','aac','-ar','44100','-b:a','192k',str(final))
        srt(subs,work/'captions.srt',offset=4.0)
        # chapters
        ch=[]; 
        for seg,(a,b) in zip(script['segments'],segtimes):
            if seg.get('chapter'): t=int(a+4) if ch else 0; ch.append(f"{t//60}:{t%60:02} {seg['chapter']}")
        script['description']+= "\n\nChapters:\n"+'\n'.join(ch)
    script['description']+= "\n\nImagery: NASA (public domain), mainly NASA/JPL-Caltech. Narration: AI voice. Music: original VYROX score.\n\n"+' '.join(script.get('hashtags',[]))
    (work/'credits.txt').write_text('\n'.join(sorted(credits)))
    meta={k:script[k] for k in ('title','description','tags')}; meta['kind']=kind
    (work/'metadata.json').write_text(json.dumps(meta,indent=1))
    first=[p for p,_ in order] or sorted(work.glob('img_*.jpg'))
    import thumb; thumb.make(script,first,work/'thumbnail.jpg',short)
    return work
if __name__=='__main__':
    print(produce(sys.argv[1],sys.argv[2]))
