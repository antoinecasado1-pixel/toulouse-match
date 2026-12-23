# 🌳 Arbre généalogique

Application Streamlit pour construire l'arbre généalogique d'une famille.
Au premier lancement, complétez la fiche de la première personne, ou utilisez
« Restaurer une copie » pour reprendre un arbre existant.

## Lancer l'application

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Utilisation

1. Choisissez une personne dans la barre de gauche.
2. Ajoutez un père ou une mère, un enfant, un(e) conjoint(e), un frère ou une sœur.
3. Complétez ou corrigez sa fiche dans l'onglet « Fiche de la personne ».

## Vos données

L'arbre est enregistré dans `data/famille.json`, exclu de Git pour que les
informations de la famille ne soient pas publiées avec le code. Pensez à
utiliser « Télécharger une copie » régulièrement.

L'application n'a pas de mot de passe : si vous la mettez en ligne, toute
personne qui y accède peut lire et modifier l'arbre. Sur un hébergement comme
Streamlit Community Cloud, le fichier peut aussi être effacé au redémarrage.
