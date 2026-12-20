"""Tests locaux de jaay-catalogue, sans AWS : la table est remplacée par une fausse.

Lancer depuis la racine du dépôt :  python -m unittest tests.test_catalogue -v
"""

import importlib
import json
import os
import sys
import types
import unittest
from decimal import Decimal
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


class FausseTable:
    """Imite table.query de DynamoDB, avec deux pages de résultats."""

    def __init__(self, items, taille_page=2):
        self.items = items
        self.taille_page = taille_page
        self.appels = []

    def query(self, **arguments):
        self.appels.append(arguments)
        publies = [i for i in self.items if i.get("statut") == "publie"]
        debut = arguments.get("ExclusiveStartKey", {}).get("position", 0)
        page = publies[debut:debut + self.taille_page]
        reponse = {"Items": page}
        if debut + self.taille_page < len(publies):
            reponse["LastEvaluatedKey"] = {"position": debut + self.taille_page}
        return reponse


def charger_module(table):
    """Importe app.py avec un faux boto3, pour ne jamais toucher AWS."""
    faux_boto3 = types.ModuleType("boto3")
    faux_boto3.resource = lambda nom: types.SimpleNamespace(Table=lambda _: table)
    faux_conditions = types.ModuleType("boto3.dynamodb.conditions")

    class Key:
        def __init__(self, nom):
            self.nom = nom

        def eq(self, valeur):
            return (self.nom, valeur)

    faux_conditions.Key = Key
    sys.modules["boto3"] = faux_boto3
    sys.modules["boto3.dynamodb"] = types.ModuleType("boto3.dynamodb")
    sys.modules["boto3.dynamodb.conditions"] = faux_conditions

    os.environ["TABLE"] = "jaay-produits"
    os.environ["BASE_PHOTOS"] = "https://exemple.cloudfront.net"
    sys.path.insert(0, str(RACINE / "lambdas" / "catalogue"))
    sys.modules.pop("app", None)
    return importlib.import_module("app")


ITEMS = [
    {"id": "a", "produit": "Bissap", "prix": Decimal("1200"), "unite": "sachet", "rayon": "epices",
     "statut": "publie", "etiquettes": ["Flower"], "transcription": "bissap mille deux cents"},
    {"id": "b", "produit": "Mangues", "prix": Decimal("1000"), "unite": "kilo", "rayon": "fruits-legumes",
     "statut": "brouillon"},
    {"id": "c", "produit": "Wax", "prix": Decimal("3500.5"), "unite": "mètre", "rayon": "tissus", "statut": "publie"},
    {"id": "d", "produit": "Savon karité", "prix": Decimal("500"), "unite": "pièce", "rayon": "cosmetiques",
     "statut": "publie"},
]


def appeler(app, methode="GET", rayon=None):
    event = {"requestContext": {"http": {"method": methode}}}
    if rayon:
        event["queryStringParameters"] = {"rayon": rayon}
    reponse = app.handler(event, None)
    return reponse["statusCode"], json.loads(reponse["body"])


class TestCatalogue(unittest.TestCase):

    def setUp(self):
        self.table = FausseTable(ITEMS)
        self.app = charger_module(self.table)

    def test_ne_renvoie_que_les_produits_publies(self):
        code, corps = appeler(self.app)
        self.assertEqual(code, 200)
        self.assertEqual(sorted(p["id"] for p in corps["produits"]), ["a", "c", "d"])

    def test_lit_toutes_les_pages_de_l_index(self):
        appeler(self.app)
        self.assertEqual(len(self.table.appels), 2)
        self.assertEqual(self.table.appels[0]["IndexName"], "statut-index")

    def test_ne_montre_pas_les_champs_internes(self):
        _, corps = appeler(self.app)
        bissap = next(p for p in corps["produits"] if p["id"] == "a")
        self.assertNotIn("etiquettes", bissap)
        self.assertNotIn("transcription", bissap)
        self.assertNotIn("statut", bissap)

    def test_convertit_les_nombres_et_construit_l_url_de_la_photo(self):
        _, corps = appeler(self.app)
        par_id = {p["id"]: p for p in corps["produits"]}
        self.assertEqual(par_id["a"]["prix"], 1200)
        self.assertIsInstance(par_id["a"]["prix"], int)
        self.assertEqual(par_id["c"]["prix"], 3500.5)
        self.assertEqual(par_id["a"]["photo_url"], "https://exemple.cloudfront.net/photos/a.jpg")

    def test_filtre_par_rayon(self):
        code, corps = appeler(self.app, rayon="tissus")
        self.assertEqual(code, 200)
        self.assertEqual([p["id"] for p in corps["produits"]], ["c"])

    def test_refuse_un_rayon_inconnu(self):
        code, _ = appeler(self.app, rayon="voitures")
        self.assertEqual(code, 400)

    def test_refuse_les_autres_methodes(self):
        code, _ = appeler(self.app, methode="POST")
        self.assertEqual(code, 405)


if __name__ == "__main__":
    unittest.main()
