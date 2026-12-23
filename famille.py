"""Données de l'arbre généalogique : personnes, liens, sauvegarde et dessin."""

import json
import os
from pathlib import Path

FICHIER = Path(__file__).parent / "data" / "famille.json"
CHAMPS = ("prenom", "nom", "naissance", "lieu_naissance", "deces", "lieu_deces", "notes")
LIENS = ("Père ou mère", "Enfant", "Conjoint(e)", "Frère ou sœur")


def arbre_initial():
    racine = {champ: "" for champ in CHAMPS}
    racine["prenom"] = "Première personne"
    racine.update(id=1, parents=[], conjoints=[])
    return {"personnes": [racine]}


def valider(arbre):
    """Lève ValueError si le contenu n'est pas un arbre utilisable."""
    try:
        personnes = arbre["personnes"]
        ids = {p["id"] for p in personnes}
        correct = bool(personnes) and len(ids) == len(personnes) and all(
            isinstance(p["id"], int)
            and all(isinstance(p[champ], str) for champ in CHAMPS)
            and len(p["parents"]) <= 2
            and set(p["parents"] + p["conjoints"]) <= ids - {p["id"]}
            for p in personnes
        )
    except (KeyError, TypeError) as erreur:
        raise ValueError("Ce fichier n'est pas un arbre généalogique.") from erreur
    if not correct:
        raise ValueError("Ce fichier n'est pas un arbre généalogique.")
    return arbre


def charger(fichier=FICHIER):
    if not fichier.exists():
        return arbre_initial()
    return valider(json.loads(fichier.read_text(encoding="utf-8")))


def sauvegarder(arbre, fichier=FICHIER):
    fichier.parent.mkdir(parents=True, exist_ok=True)
    temporaire = fichier.with_suffix(".tmp")
    temporaire.write_text(json.dumps(arbre, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporaire, fichier)  # pas de fichier à moitié écrit


def par_id(arbre):
    return {p["id"]: p for p in arbre["personnes"]}


def nom_complet(personne):
    return f"{personne['prenom']} {personne['nom']}".strip()


def ajouter(arbre, id_proche, lien, infos):
    """Ajoute une personne reliée à `id_proche` et renvoie son identifiant."""
    personnes = par_id(arbre)
    proche = personnes[id_proche]
    if not infos.get("prenom", "").strip():
        raise ValueError("Le prénom est obligatoire.")
    if lien not in LIENS:
        raise ValueError(f"Lien inconnu : {lien}")
    if lien == "Père ou mère" and len(proche["parents"]) >= 2:
        raise ValueError(f"{nom_complet(proche)} a déjà deux parents.")
    if lien == "Frère ou sœur" and not proche["parents"]:
        raise ValueError("Ajoutez d'abord un père ou une mère pour relier la fratrie.")

    nouveau = {champ: infos.get(champ, "").strip() for champ in CHAMPS}
    nouveau.update(id=max(personnes) + 1, parents=[], conjoints=[])

    if lien == "Père ou mère":
        for autre in proche["parents"]:  # les deux parents forment un couple
            personnes[autre]["conjoints"].append(nouveau["id"])
            nouveau["conjoints"].append(autre)
        proche["parents"].append(nouveau["id"])
    elif lien == "Enfant":
        nouveau["parents"] = [id_proche]
        if len(proche["conjoints"]) == 1:
            nouveau["parents"].append(proche["conjoints"][0])
    elif lien == "Conjoint(e)":
        nouveau["conjoints"] = [id_proche]
        proche["conjoints"].append(nouveau["id"])
    else:
        nouveau["parents"] = list(proche["parents"])

    arbre["personnes"].append(nouveau)
    return nouveau["id"]


def supprimer(arbre, id_personne):
    if len(arbre["personnes"]) == 1:
        raise ValueError("L'arbre doit garder au moins une personne.")
    arbre["personnes"] = [p for p in arbre["personnes"] if p["id"] != id_personne]
    for p in arbre["personnes"]:
        for liste in (p["parents"], p["conjoints"]):
            if id_personne in liste:
                liste.remove(id_personne)


def _texte(valeur):
    return valeur.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def dessiner(arbre, id_selection=None):
    """Renvoie l'arbre au format Graphviz (DOT), les ancêtres en haut."""
    lignes = [
        "digraph arbre {",
        "rankdir=TB; nodesep=0.4; ranksep=0.5;",
        'node [shape=box, style="rounded,filled", fillcolor="#f4efe6", '
        'color="#8a7b62", fontname="Helvetica", fontcolor="#222222"];',
        'edge [dir=none, color="#8a7b62"];',
    ]
    unions = {}  # couple ou parents -> enfants
    for p in arbre["personnes"]:
        etiquette = [_texte(nom_complet(p))]
        if p["naissance"]:
            etiquette.append("Naissance : " + _texte(p["naissance"]))
        if p["deces"] or p["lieu_deces"]:
            etiquette.append("† " + _texte(" à ".join(filter(None, (p["deces"], p["lieu_deces"])))))
        couleur = ', fillcolor="#f6d98b", penwidth=2' if p["id"] == id_selection else ""
        lignes.append(f'p{p["id"]} [label="' + "\\n".join(etiquette) + f'"{couleur}];')
        if p["parents"]:
            unions.setdefault(tuple(sorted(p["parents"])), []).append(p["id"])
        for conjoint in p["conjoints"]:
            unions.setdefault(tuple(sorted((p["id"], conjoint))), [])

    for numero, (membres, enfants) in enumerate(unions.items()):
        union = f"u{numero}"
        lignes.append(f'{union} [shape=point, width=0.08, color="#8a7b62"];')
        lignes += [f"p{m} -> {union};" for m in membres]
        lignes += [f"{union} -> p{e};" for e in enfants]
        if len(membres) == 2:
            lignes.append(f"{{rank=same; p{membres[0]}; p{membres[1]};}}")

    lignes.append("}")
    return "\n".join(lignes)
