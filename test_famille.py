import tempfile
import unittest
from pathlib import Path

import famille


class TestFamille(unittest.TestCase):
    def setUp(self):
        self.arbre = famille.arbre_initial()

    def ajouter(self, proche, lien, prenom):
        return famille.ajouter(self.arbre, proche, lien, {"prenom": prenom})

    def test_liens(self):
        pere = self.ajouter(1, "Père ou mère", "A")
        mere = self.ajouter(1, "Père ou mère", "B")
        frere = self.ajouter(1, "Frère ou sœur", "C")
        conjoint = self.ajouter(1, "Conjoint(e)", "D")
        enfant = self.ajouter(1, "Enfant", "E")
        p = famille.par_id(self.arbre)
        self.assertEqual(p[frere]["parents"], [pere, mere])
        self.assertIn(mere, p[pere]["conjoints"])
        self.assertEqual(p[enfant]["parents"], [1, conjoint])
        famille.valider(self.arbre)

    def test_refus(self):
        with self.assertRaises(ValueError):
            self.ajouter(1, "Frère ou sœur", "A")
        with self.assertRaises(ValueError):
            self.ajouter(1, "Enfant", "  ")
        with self.assertRaises(ValueError):
            famille.supprimer(self.arbre, 1)
        with self.assertRaises(ValueError):
            famille.valider({"personnes": [{"id": 1}]})

    def test_sauvegarde_et_suppression(self):
        enfant = self.ajouter(1, "Enfant", 'Guillemet "x"')
        with tempfile.TemporaryDirectory() as dossier:
            fichier = Path(dossier) / "f.json"
            famille.sauvegarder(self.arbre, fichier)
            self.assertEqual(famille.charger(fichier), self.arbre)
        self.assertIn('\\"x\\"', famille.dessiner(self.arbre))
        famille.supprimer(self.arbre, 1)
        self.assertEqual(famille.par_id(self.arbre)[enfant]["parents"], [])


if __name__ == "__main__":
    unittest.main()
