"""Tests des règles d'extraction (HA7) : dix phrases types, plus les cas de doute.

Lancer depuis la racine du dépôt :  python -m unittest tests.test_extraction -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lambdas" / "extraction"))
from regles import extraire  # noqa: E402

DIX_PHRASES = [
    ("Mangues de Casamance, mille francs le kilo.", "Mangues de Casamance", 1000, "kilo"),
    ("Bissap séché, cinq cents francs le sachet", "Bissap séché", 500, "sachet"),
    ("Wax hollandais à trois mille cinq cents francs le mètre", "Wax hollandais", 3500, "mètre"),
    ("Huile de palme 1500 francs le litre", "Huile de palme", 1500, "litre"),
    ("Savon au karité, deux cent cinquante francs la pièce", "Savon au karité", 250, "pièce"),
    ("Tomates, 1 000 F le tas", "Tomates", 1000, "tas"),
    ("Bonjour, j'ai du poivre de Sélim à deux mille francs le sachet", "Poivre de Sélim", 2000, "sachet"),
    ("Panier tressé quinze mille francs CFA la pièce", "Panier tressé", 15000, "pièce"),
    ("Ditakh, quatre-vingt-dix francs la pièce", "Ditakh", 90, "pièce"),
    ("Thiouraye, deux mille cinq cents francs le sachet", "Thiouraye", 2500, "sachet"),
]


class TestDixPhrases(unittest.TestCase):

    def test_dix_phrases_types(self):
        for phrase, produit, prix, unite in DIX_PHRASES:
            with self.subTest(phrase=phrase):
                resultat = extraire(phrase)
                self.assertEqual(resultat["prix"], prix)
                self.assertEqual(resultat["unite"], unite)
                self.assertEqual(resultat["produit"], produit)


class TestNombres(unittest.TestCase):

    def test_nombres_en_lettres(self):
        cas = {
            "soixante-dix francs": 70, "quatre-vingts francs": 80, "cent francs": 100,
            "mille deux cents francs": 1200, "vingt et un mille francs": 21000,
            "deux cent mille francs": 200000, "soixante-quinze francs": 75,
        }
        for texte, attendu in cas.items():
            with self.subTest(texte=texte):
                self.assertEqual(extraire("Article " + texte)["prix"], attendu)

    def test_chiffres_ecrits_de_plusieurs_facons(self):
        for texte in ("1000 francs", "1 000 francs", "1.000 francs", "1000F", "1000 FCFA"):
            with self.subTest(texte=texte):
                self.assertEqual(extraire("Mangues " + texte)["prix"], 1000)


class TestDoutes(unittest.TestCase):

    def test_deux_prix_differents_laissent_le_prix_vide(self):
        resultat = extraire("Mangues mille francs ou mille deux cents francs le kilo")
        self.assertIsNone(resultat["prix"])
        self.assertEqual(resultat["unite"], "kilo")

    def test_un_nombre_sans_monnaie_n_est_pas_un_prix(self):
        self.assertIsNone(extraire("Trois kilos de mangues")["prix"])

    def test_un_kilo_n_est_pas_un_prix(self):
        resultat = extraire("Mangues, mille francs un kilo")
        self.assertEqual(resultat["prix"], 1000)
        self.assertEqual(resultat["unite"], "kilo")

    def test_prix_absurde_laisse_vide(self):
        self.assertIsNone(extraire("Mangues cinq francs le kilo")["prix"])

    def test_phrase_sans_prix(self):
        resultat = extraire("Mangues de Casamance très sucrées, le kilo")
        self.assertIsNone(resultat["prix"])
        self.assertEqual(resultat["produit"], "Mangues de Casamance très sucrées")

    def test_phrase_vide(self):
        self.assertEqual(extraire(""), {"produit": None, "prix": None, "unite": None})

    def test_melange_francais_wolof(self):
        # « ñaari junni » (deux mille en wolof) n'est pas compris : le prix reste vide,
        # et la vendeuse le complétera. L'unité française, elle, est trouvée.
        resultat = extraire("Mango yi, ñaari junni francs kilo bi")
        self.assertIsNone(resultat["prix"])
        self.assertEqual(resultat["unite"], "kilo")


class TestCorrections(unittest.TestCase):

    def test_manque_entendu_pour_mangue(self):
        # Transcription réelle du 20/12, avec et sans le vocabulaire jaay-marche
        resultat = extraire("Manque de casamance, 1000 francs le kilo.")
        self.assertEqual(resultat["produit"], "Mangue de Casamance")
        self.assertEqual(resultat["prix"], 1000)

    def test_erreurs_de_la_mesure_pa6(self):
        # Transcriptions réelles de docs/mesures-voix.md
        cas = {
            "Bisssap séchée, 1200 francs le sachet.": "Bissap séchée",
            "Mango de Casamance 1 000 francs le kilo.": "Mangue de Casamance",
            "mangangues de Casamance 1 000 francs le kilo.": "Mangues de Casamance",
            "Pagax, 3 000 francs le mètre.": "Pagne wax",
            "Gombe frais, 500 francs le tas.": "Gombo frais",
        }
        for texte, nom in cas.items():
            with self.subTest(texte=texte):
                self.assertEqual(extraire(texte)["produit"], nom)

    def test_seul_le_premier_mot_est_corrige(self):
        self.assertEqual(extraire("Bissap qui ne manque jamais, 500 francs le sachet")["produit"],
                         "Bissap qui ne manque jamais")


if __name__ == "__main__":
    unittest.main()
