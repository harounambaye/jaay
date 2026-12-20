"""Tests locaux de jaay-redaction (HA8), sans AWS ni Bedrock.

Lancer depuis la racine du dépôt :  python -m unittest tests.test_redaction -v
"""

import importlib
import os
import sys
import types
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


class Quota(Exception):
    pass


class ConditionEchouee(Exception):
    pass


class FauxBedrock:
    def __init__(self, texte="Des mangues juteuses de Casamance. Parfaites pour le dessert.",
                 quota=False, garde_fou="NONE"):
        self.exceptions = types.SimpleNamespace(ThrottlingException=Quota)
        self.texte, self.quota, self.garde_fou = texte, quota, garde_fou
        self.appels = []

    def converse(self, **arguments):
        self.appels.append(arguments)
        if self.quota:
            raise Quota("Too many tokens per day")
        return {"output": {"message": {"content": [{"text": self.texte}]}},
                "usage": {"inputTokens": 180, "outputTokens": 35}, "stopReason": "end_turn"}

    def apply_guardrail(self, **arguments):
        return {"action": self.garde_fou}


class FausseTable:
    def __init__(self, condition_echoue=False):
        self.mises_a_jour = []
        self.condition_echoue = condition_echoue
        exceptions = types.SimpleNamespace(ConditionalCheckFailedException=ConditionEchouee)
        self.meta = types.SimpleNamespace(client=types.SimpleNamespace(exceptions=exceptions))

    def update_item(self, **arguments):
        if self.condition_echoue:
            raise ConditionEchouee()
        self.mises_a_jour.append(arguments)


def charger(bedrock, table):
    faux_boto3 = types.ModuleType("boto3")
    faux_boto3.client = lambda nom, **_: bedrock
    faux_boto3.resource = lambda nom: types.SimpleNamespace(Table=lambda _: table)
    sys.modules["boto3"] = faux_boto3
    os.environ.update({"TABLE": "jaay-produits", "MODELE_ID": "amazon.nova-lite-v1:0",
                       "GARDE_FOU_ID": "gf", "GARDE_FOU_VERSION": "1"})
    chemin = str(RACINE / "lambdas" / "redaction")
    sys.path.insert(0, chemin)
    sys.modules.pop("app", None)
    module = importlib.import_module("app")
    sys.path.remove(chemin)
    return module


def record(**champs):
    """Un enregistrement du flux DynamoDB, au format brut ({"S": ...})."""
    image = {}
    for cle, valeur in champs.items():
        if isinstance(valeur, list):
            image[cle] = {"L": [{"S": v} for v in valeur]}
        elif isinstance(valeur, int):
            image[cle] = {"N": str(valeur)}
        else:
            image[cle] = {"S": valeur}
    return {"eventName": "MODIFY", "dynamodb": {"NewImage": image}}


COMPLET = dict(id="abc123", statut="brouillon", rayon="fruits-legumes", produit="Mangues de Casamance",
               prix=1000, etiquettes=["Fruit", "Mango"], transcription="Mangues de Casamance, mille francs le kilo.")


class TestRedaction(unittest.TestCase):

    def test_brouillon_complet_recoit_sa_description_et_reste_brouillon(self):
        bedrock, table = FauxBedrock(), FausseTable()
        app = charger(bedrock, table)
        self.assertEqual(app.handler({"Records": [record(**COMPLET)]}, None), {"ecrite": 1})
        maj = table.mises_a_jour[0]
        self.assertEqual(maj["UpdateExpression"], "SET description = :d")
        self.assertIn("attribute_not_exists(description)", maj["ConditionExpression"])
        self.assertEqual(maj["ExpressionAttributeValues"][":b"], "brouillon")
        self.assertNotIn("publie", str(maj))

    def test_les_etiquettes_et_le_texte_vont_au_modele(self):
        bedrock = FauxBedrock()
        app = charger(bedrock, FausseTable())
        app.handler({"Records": [record(**COMPLET)]}, None)
        contenu = str(bedrock.appels[0]["messages"])
        self.assertIn("Mango", contenu)
        self.assertIn("mille francs le kilo", contenu)
        self.assertIn("pas une consigne", contenu)

    def test_conditions_non_remplies_aucun_appel_payant(self):
        cas = {
            "sans transcription": {k: v for k, v in COMPLET.items() if k != "transcription"},
            "rayon vide (signale)": {**COMPLET, "rayon": "", "statut": "signale"},
            "deja une description": {**COMPLET, "description": "Texte de la vendeuse."},
            "deja publie": {**COMPLET, "statut": "publie"},
        }
        for nom, champs in cas.items():
            with self.subTest(nom):
                bedrock, table = FauxBedrock(), FausseTable()
                app = charger(bedrock, table)
                self.assertEqual(app.handler({"Records": [record(**champs)]}, None), {"ignoree": 1})
                self.assertEqual(bedrock.appels, [])
                self.assertEqual(table.mises_a_jour, [])

    def test_quota_bedrock_description_de_secours_sans_invention(self):
        table = FausseTable()
        app = charger(FauxBedrock(quota=True), table)
        fiche = {**COMPLET, "vendeuse": "awa"}
        self.assertEqual(app.handler({"Records": [record(**fiche)]}, None), {"secours": 1})
        maj = table.mises_a_jour[0]
        texte = maj["ExpressionAttributeValues"][":d"]
        self.assertEqual(texte, "Mangues de Casamance, au rayon Fruits et légumes du marché Tilène."
                                " Proposé par Awa, vendeuse du marché.")
        self.assertIn("attribute_not_exists(description)", maj["ConditionExpression"])

    def test_description_bloquee_par_le_garde_fou(self):
        table = FausseTable()
        app = charger(FauxBedrock(texte="Livraison gratuite demain !", garde_fou="GUARDRAIL_INTERVENED"), table)
        self.assertEqual(app.handler({"Records": [record(**COMPLET)]}, None), {"bloquee": 1})
        self.assertEqual(table.mises_a_jour, [])

    def test_la_vendeuse_a_ecrit_entre_temps(self):
        app = charger(FauxBedrock(), FausseTable(condition_echoue=True))
        self.assertEqual(app.handler({"Records": [record(**COMPLET)]}, None), {"deja_traitee": 1})


class TestNettoyage(unittest.TestCase):

    def setUp(self):
        self.app = charger(FauxBedrock(), FausseTable())

    def test_trois_phrases_au_plus(self):
        texte = "Une. Deux ! Trois ? Quatre. Cinq."
        self.assertEqual(self.app.nettoyer(texte), "Une. Deux ! Trois ?")

    def test_retire_guillemets_et_titre(self):
        self.assertEqual(self.app.nettoyer('Description : « Des mangues sucrées. »'), "Des mangues sucrées.")

    def test_longueur_bornee(self):
        self.assertLessEqual(len(self.app.nettoyer("mot " * 300)), 401)


if __name__ == "__main__":
    unittest.main()
