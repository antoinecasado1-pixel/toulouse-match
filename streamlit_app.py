import json

import streamlit as st

import famille

st.set_page_config(page_title="Arbre généalogique", page_icon="🌳", layout="wide")


def enregistrer(arbre, message, selection=None):
    famille.sauvegarder(arbre)
    st.session_state.message = message
    if selection is not None:
        st.session_state.suivante = selection
    st.rerun()


def champs_personne(valeurs):
    gauche, droite = st.columns(2)
    return {
        "prenom": gauche.text_input("Prénom", valeurs.get("prenom", "")),
        "nom": droite.text_input("Nom", valeurs.get("nom", "")),
        "naissance": gauche.text_input("Date de naissance", valeurs.get("naissance", "")),
        "lieu_naissance": droite.text_input("Lieu de naissance", valeurs.get("lieu_naissance", "")),
        "deces": gauche.text_input("Date de décès", valeurs.get("deces", "")),
        "lieu_deces": droite.text_input("Lieu de décès", valeurs.get("lieu_deces", "")),
        "notes": st.text_area("Notes et souvenirs", valeurs.get("notes", "")),
    }


arbre = famille.charger()
personnes = famille.par_id(arbre)

st.title("🌳 Arbre généalogique")
if "message" in st.session_state:
    st.success(st.session_state.pop("message"))

# La sélection doit être changée avant la création du menu déroulant.
if "suivante" in st.session_state:
    st.session_state.selection = st.session_state.pop("suivante")
if st.session_state.get("selection") not in personnes:
    st.session_state.selection = min(personnes)

with st.sidebar:
    choix = st.selectbox(
        "Personne sélectionnée",
        list(personnes),
        format_func=lambda i: famille.nom_complet(personnes[i]),
        key="selection",
    )
    st.caption(f"{len(personnes)} personne(s) dans l'arbre")

    st.divider()
    st.download_button(
        "Télécharger une copie",
        json.dumps(arbre, ensure_ascii=False, indent=2),
        file_name="famille.json",
        mime="application/json",
    )
    fichier = st.file_uploader("Restaurer une copie", type="json")
    if fichier and st.button("Remplacer l'arbre par cette copie"):
        try:
            copie = famille.valider(json.load(fichier))
        except ValueError as erreur:
            st.error(f"Restauration impossible : {erreur}")
        else:
            enregistrer(copie, "Copie restaurée.")

personne = personnes[choix]
st.graphviz_chart(famille.dessiner(arbre, choix))

ajout, fiche = st.tabs(["Ajouter un proche", "Fiche de la personne"])

with ajout:
    lien = st.radio(f"Lien avec {famille.nom_complet(personne)}", famille.LIENS, horizontal=True)
    with st.form(f"ajout-{choix}", clear_on_submit=False):
        infos = champs_personne({})
        if st.form_submit_button("Ajouter à l'arbre", type="primary"):
            try:
                famille.ajouter(arbre, choix, lien, infos)
            except ValueError as erreur:
                st.error(str(erreur))
            else:
                enregistrer(arbre, f"{infos['prenom']} a rejoint l'arbre.")

with fiche:
    with st.form(f"fiche-{choix}"):
        infos = champs_personne(personne)
        if st.form_submit_button("Enregistrer"):
            if infos["prenom"].strip():
                personne.update({cle: valeur.strip() for cle, valeur in infos.items()})
                enregistrer(arbre, "Fiche enregistrée.")
            else:
                st.error("Le prénom est obligatoire.")
    if len(personnes) > 1:
        confirme = st.checkbox("Je confirme la suppression", key=f"confirme-{choix}")
        if st.button("Supprimer cette personne", disabled=not confirme):
            famille.supprimer(arbre, choix)
            enregistrer(arbre, "Personne supprimée.")
