# Génère la bande-son: beat original + extrait de l'exemple (avec son propre son) pendant la scène 3.
import numpy as np, wave, subprocess, sys, os
SR=44100;D=43;N=SR*D;rng=np.random.default_rng(7)
mix=np.zeros(N);bpm=104;b=60/bpm
def add(sig,start,buf=None):
    buf=mix if buf is None else buf
    i=int(start*SR);j=min(N,i+len(sig))
    if 0<=i<N: buf[i:j]+=sig[:j-i]
def kick(v=1):
    x=np.arange(int(.45*SR))/SR;f=130*np.exp(-x*26)+40;return np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-x*7)*v
def clap(v=1):
    x=np.arange(int(.25*SR))/SR;n=rng.standard_normal(len(x));n=np.convolve(n,np.ones(3)/3,'same')
    e=np.exp(-x*22)+.6*np.exp(-np.mod(x,.012)*200)*np.exp(-x*12);return n*e*v*.7
def hat(v=1):
    x=np.arange(int(.05*SR))/SR;n=np.diff(rng.standard_normal(len(x)),prepend=0);return n*np.exp(-x*90)*v*.5
def sub(f,d,v=1):
    x=np.arange(int(d*SR))/SR;return np.sin(2*np.pi*f*x*(1+.04*np.exp(-x*20)))*np.exp(-x*2.4)*np.minimum(1,x*200)*v
def hit(v=1):
    x=np.arange(int(1.0*SR))/SR;n=rng.standard_normal(len(x));n=np.convolve(n,np.ones(40)/40,'same')
    return (np.sin(2*np.pi*(48*np.exp(-x*2)+28)*x)*np.exp(-x*4)+n*np.exp(-x*9)*.4)*v
def stab(freqs,d,v=1):
    x=np.arange(int(d*SR))/SR;s=sum(np.sign(np.sin(2*np.pi*f*x))*.5+np.sin(2*np.pi*f*x) for f in freqs)/len(freqs)
    return s*np.exp(-x*7)*v*.4
# scene starts where the beat should restart / hit
cuts=[0,1.25,2.5,3.75,5.0,8.6,27.6,36.6]
roots=[55,55,49,41,55,55,49,41]
for c in cuts: add(hit(.55),c+.05)
# intro: word cuts get a kick+stab (0-5)
for i,c in enumerate(cuts[:4]):
    add(kick(.9),c+.05);add(stab([220*[1,1.122,1.335,1.5][i],330*[1,1.122,1.335,1.5][i]],.5,.5),c+.05)
    add(sub(roots[i]*[1,1.1,1.2,1.3][i],1.1,.55),c+.05)
def beat(t0,t1,vol=1):
    n=int((t1-t0)/b)+1
    for i in range(n):
        tt=t0+i*b
        if tt>=t1:break
        k=i%8
        if k in (0,3,6):add(kick(.9*vol),tt)
        if i%2==1:add(clap(.8*vol),tt)
        add(hat(.4*vol),tt+b/2);add(hat(.25*vol),tt)
        if k in (0,4):add(sub(roots[(i//8)%4]*1.0,b*1.8,.55*vol),tt)
beat(5.0,8.4,1.0)
# scene 3 is silent for music (example audio plays); beat comes back with S4
beat(27.6,43,1.0)
for tt in np.arange(27.6,36.6,b*2):add(stab([220,261.6,329.6],.4,.5),tt)
for tt in np.arange(36.6,42.6,b*2):add(stab([196,233,293.7],.4,.6),tt)
# music envelope: silent during the example
t=np.arange(N)/SR
env=np.ones(N)
env*=1-np.clip((t-8.4)/.25,0,1)*np.clip((27.6-t)/.01,0,1)*(t<27.6)  # fade-out before S3
mix*=env
mix*=np.minimum(1,(D-t)/1.2)
mix=mix/np.max(np.abs(mix))*.8
# example audio (own sound) 9.2 -> 27.4, mono -> same buffer
src=os.path.join(os.path.dirname(os.path.abspath(__file__)),'assets/clips/example.mov')
VS,VL=9.2,18.2
if os.path.exists(src):
    raw=subprocess.run(['ffmpeg','-v','error','-i',src,'-t',str(VL),'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
    ex=np.frombuffer(raw,dtype='<f4').astype(np.float64)
    x=np.arange(len(ex))/SR;ex*=np.minimum(1,x/.25)*np.minimum(1,(VL-x)/.8)*.95
    add(ex,VS)
mix=np.clip(mix,-1,1)
os.makedirs('out',exist_ok=True)
w=wave.open('out/music.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((mix*32767).astype('<i2').tobytes());w.close()
print('ok',len(mix)/SR)
