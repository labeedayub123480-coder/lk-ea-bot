"""Original ambient cinematic bed, generated from scratch (no licence needed)."""
import numpy as np, soundfile as sf
def make(path, seconds, seed=0, sr=44100):
    rng=np.random.default_rng(seed); t=np.arange(int(seconds*sr))/sr
    roots=[[55,82.4,110,164.8],[49,73.4,98,146.8],[43.65,65.4,87.3,130.8],[51.9,77.8,103.8,155.6]]
    rng.shuffle(roots); seg=12.0; out=np.zeros_like(t)
    for i,ch in enumerate(roots*int(seconds//(seg*4)+2)):
        a=i*seg; m=(t>=a-3)&(t<a+seg+3)
        if not m.any(): continue
        tt=t[m]-a; env=np.clip(np.minimum((tt+3)/4,(seg+3-tt)/4),0,1)
        for f in ch:
            out[m]+=env*(np.sin(2*np.pi*f*t[m])+.3*np.sin(2*np.pi*f*2.003*t[m]))*.06
    noise=np.convolve(rng.standard_normal(len(t)),np.ones(400)/400,'same')
    out+=noise*.35*(0.6+0.4*np.sin(2*np.pi*t/23))
    out*=np.clip(np.minimum(t/3,(seconds-t)/3),0,1)
    out/=np.abs(out).max()+1e-9; out*=.5
    sf.write(path,np.stack([out,np.roll(out,900)],1),sr)
