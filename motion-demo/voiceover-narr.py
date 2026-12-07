import json,time,os,logging
import torch
from omnivoice.models.omnivoice import OmniVoice
from omnivoice.utils.audio import save_audio
from omnivoice.utils.dtype import tts_dtype_name
N=[
(3.3,10.9,"Depuis l'arrivée d'Askou, le TFC change de visage : ne plus subir les matchs, mais les contrôler. Que veut construire le coach danois ?"),
(11.1,23.9,"Avant, le TFC jouait plus direct, en transition. Askou, lui, revient à la maîtrise du ballon : avoir le ballon, dicter le rythme, et désorganiser l'adversaire pour créer des espaces."),
(24.1,33.4,"Son système : un quatre-deux-deux-deux. Deux milieux défensifs pour construire et équilibrer, et deux joueurs entre les lignes pour créer des décalages."),
(33.6,38.4,"Deux attaquants fixent la défense, avec des solutions dans l'axe comme sur les côtés."),
(38.6,44.9,"Mais le système ne fait pas tout. Les joueurs offensifs ne sont pas enfermés dans des positions fixes."),
(45.1,51.9,"Ils permutent, décrochent, prennent la profondeur, portés par une structure solide."),
(52.1,58.9,"Sans ballon, Askou veut presser haut, pour empêcher l'adversaire de construire et réduire son temps de réflexion."),
(59.1,65.4,"Récupérer haut, et repartir immédiatement vers l'avant. Dominer avec le ballon, comme sans."),
(65.6,71.9,"Cette philosophie comporte des risques : une perte de balle en relance peut exposer toute l'équipe."),
(72.1,81.4,"Le pressing exige coordination et grosse dépense physique. Il faut du temps, et l'adhésion des joueurs. Mais Askou assume : le courage plutôt que renoncer."),
(81.6,85.7,"Une nouvelle identité : moins de moyens, mais plus de projet."),
(85.9,87.2,"Jusqu'où ira-t-il ?"),
(87.4,90.0,"Avec Askou, le TFC veut voir plus grand."),
]
dev='cpu'
m=OmniVoice.from_pretrained('k2-fsa/OmniVoice',device_map=dev,dtype=getattr(torch,tts_dtype_name(dev)),allow_tokenizer_fallback=True)
sr=m.sampling_rate; ref=None
for k,(a,b,t) in enumerate(N):
    out=f'g{k:02d}.wav'
    if os.path.exists(out):
        if k==0: ref=(out,t)
        continue
    kw=dict(text=t,language='fr',num_step=48,guidance_scale=2.0)
    if k==0: kw['instruct']='male, moderate pitch'
    else: kw['ref_audio']=ref[0]; kw['ref_text']=ref[1]
    t0=time.time(); au=m.generate(**kw); save_audio(out,au[0],sr)
    if k==0: ref=(out,t)
    print(k,round(time.time()-t0),'s',out,flush=True)
json.dump(N,open('narr2.json','w')); print('ALL DONE',flush=True)
