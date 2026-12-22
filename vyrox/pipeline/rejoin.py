import sys,subprocess,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).parent))
from produce import join
def durs(f):
    o=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_type,duration','-of','csv=p=0',str(f)],capture_output=True,text=True).stdout.split()
    return {l.split(',')[0]:float(l.split(',')[1]) for l in o}
for d in sys.argv[1:]:
    d=pathlib.Path(d); f=d/'final.mp4'; x=durs(f)
    if abs(x['video']-x['audio'])>1: join(d/'main.mp4',f); print('fixed',d.name,durs(f))
    else: print('ok',d.name,x)
