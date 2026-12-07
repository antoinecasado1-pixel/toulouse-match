# Génère une musique d'ambiance (synthé, libre de droits) de 45 s. Remplaçable par ton propre morceau: out/music.wav
import numpy as np, wave
SR=44100;D=45;N=SR*D;t=np.arange(N)/SR;bpm=118;b=60/bpm
rng=np.random.default_rng(3)
mix=np.zeros(N)
def add(sig,start):
    i=int(start*SR);j=min(N,i+len(sig))
    if i<N: mix[i:j]+=sig[:j-i]
def kick(v=1):
    x=np.arange(int(.35*SR))/SR;f=120*np.exp(-x*22)+42;ph=2*np.pi*np.cumsum(f)/SR
    return np.sin(ph)*np.exp(-x*9)*v
def hat(v=1):
    x=np.arange(int(.06*SR))/SR;n=rng.standard_normal(len(x));n=np.diff(n,prepend=0);return n*np.exp(-x*70)*v
def impact(v=1):
    x=np.arange(int(1.6*SR))/SR;n=rng.standard_normal(len(x));
    k=np.convolve(n,np.ones(60)/60,'same');return (np.sin(2*np.pi*(55*np.exp(-x*1.2)+30)*x)*np.exp(-x*3)+k*np.exp(-x*5)*.5)*v
def riser(d,v=1):
    x=np.arange(int(d*SR))/SR;n=rng.standard_normal(len(x));n=np.convolve(n,np.ones(8)/8,'same')
    return n*(x/d)**2.2*v*.6
def pad(freqs,d,v=1):
    x=np.arange(int(d*SR))/SR;s=sum(np.sin(2*np.pi*f*x)+.4*np.sin(2*np.pi*f*2.003*x) for f in freqs)/len(freqs)
    e=np.minimum(1,x/1.2)*np.minimum(1,(d-x)/1.2);return s*e*v
def bass(f,d,v=1):
    x=np.arange(int(d*SR))/SR;s=np.sin(2*np.pi*f*x)+.3*np.sin(2*np.pi*2*f*x);return s*np.exp(-x*2.2)*v
scenes=[0,5.2,10.8,21.4,33.4,39.4]
# chords (Am - F - C - G) every 4 beats*2
chords=[[110,164.8,220,261.6],[87.3,130.8,174.6,220],[130.8,196,261.6,329.6],[98,146.8,196,246.9]]
bar=b*4
for k in range(int(D/bar)+1):
    add(pad(chords[k%4],bar*1.05,.16),k*bar)
    root=[55,43.65,65.4,49][k%4]
    if k*bar>=5.0:
        for q in range(4):add(bass(root,b*.9,.35),k*bar+q*b)
# drums
for i in range(int(D/b)+1):
    tt=i*b
    if tt<5.0: 
        if i%4==0 and tt>=2: add(kick(.5),tt)
        continue
    if tt>=43.5: continue
    add(kick(.9),tt)
    add(hat(.28),tt+b/2)
    if i%2==1 and tt>10: add(hat(.18),tt)
for s in scenes: add(impact(.55),s+.05)
for s in scenes[1:]: add(riser(1.0,.5),s-1.0)
# arp
notes=[220,261.6,329.6,392,329.6,261.6]
for i in range(int((D-5)/(b/2))):
    tt=5+i*b/2
    if tt>43:break
    f=notes[i%6]*[1,.7937,1.189,.8909][int(tt/bar)%4]
    x=np.arange(int(.25*SR))/SR;add(np.sin(2*np.pi*f*x)*np.exp(-x*9)*.07,tt)
mix*=np.minimum(1,t/.5)*np.minimum(1,(D-t)/2.0)
mix=mix/np.max(np.abs(mix))*.85
w=wave.open('out/music.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((mix*32767).astype('<i2').tobytes());w.close()
print('ok')
