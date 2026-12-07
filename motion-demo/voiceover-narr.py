import json,sys,time,logging
import torch
from omnivoice.models.omnivoice import OmniVoice
from omnivoice.utils.audio import save_audio
from omnivoice.utils.dtype import tts_dtype_name
# (start, end, text)
N=[
(3.3,6.1,"Depuis l'arrivée d'Askou, le TFC change de visage."),
(6.3,8.5,"Ne plus subir : contrôler les matchs."),
(8.7,10.9,"Que veut construire le coach danois ?"),
(11.1,14.4,"Avant, le TFC jouait plus direct, en transition."),
(14.6,17.9,"Askou revient à la maîtrise du ballon."),
(18.1,20.9,"Avoir le ballon, dicter le rythme."),
(21.1,23.9,"Pour désorganiser, créer des espaces, accélérer."),
(24.1,26.9,"Son système : un 4-2-2-2, riche en combinaisons."),
(27.1,29.9,"Deux milieux défensifs construisent et équilibrent."),
(30.1,33.4,"Deux joueurs entre les lignes créent des décalages."),
(33.6,35.9,"Deux attaquants fixent la défense."),
(36.1,38.4,"Dans l'axe, comme sur les côtés."),
(38.6,40.9,"Mais le système ne fait pas tout."),
(41.1,44.9,"Les offensifs ne sont pas enfermés dans des positions fixes."),
(45.1,48.9,"Ils permutent, décrochent, prennent la profondeur."),
(49.1,51.9,"Une structure solide libère les individualités."),
(52.1,54.9,"Sans ballon, Askou veut presser haut."),
(55.1,58.9,"Empêcher l'adversaire de construire, réduire son temps de réflexion."),
(59.1,62.4,"Récupérer haut, et repartir immédiatement vers l'avant."),
(62.6,65.4,"Dominer avec le ballon, comme sans."),
(65.6,67.9,"Cette philosophie comporte des risques."),
(68.1,71.9,"Une perte de balle en relance expose toute l'équipe."),
(72.1,75.4,"Le pressing exige coordination et grosse dépense physique."),
(75.6,78.4,"Il faut du temps, et l'adhésion des joueurs."),
(78.6,81.4,"Askou assume : le courage plutôt que renoncer."),
(81.6,85.7,"Une nouvelle identité : moins de moyens, mais plus de projet."),
(85.9,87.2,"Jusqu'où ira-t-il ?"),
(87.4,90.0,"Avec Askou, le TFC veut voir plus grand."),
]
logging.basicConfig(level=logging.WARNING)
dev='cpu'
m=OmniVoice.from_pretrained('k2-fsa/OmniVoice',device_map=dev,dtype=getattr(torch,tts_dtype_name(dev)),allow_tokenizer_fallback=True)
sr=m.sampling_rate
ref=None
for k,(a,b,t) in enumerate(N):
    out=f'n{k:02d}.wav'
    import os
    if os.path.exists(out):
        if k==0: ref=(out,t)
        continue
    kw=dict(text=t,language='fr',duration=(b-a))
    if k==0: kw['instruct']='male, moderate pitch'
    else: kw['ref_audio']=ref[0]; kw['ref_text']=ref[1]
    t0=time.time()
    au=m.generate(**kw)
    save_audio(out,au[0],sr)
    if k==0: ref=(out,t)
    print(k,round(time.time()-t0),'s',out,flush=True)
json.dump([(a,b,t) for a,b,t in N],open('narr.json','w'))
print('ALL DONE',flush=True)
