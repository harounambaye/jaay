"""Tests locaux de jaay-depot, sans AWS : S3 et Parameter Store sont remplacés par des faux.

Lancer depuis la racine du dépôt :  python -m unittest tests.test_depot -v
"""

import importlib
import json
import os
import sys
import types
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CODE = "code-de-test-1234"


class FauxS3:
    def __init__(self):
        self.appels = []

    def generate_presigned_post(self, **arguments):
        self.appels.append(arguments)
        return {"url": "https://exemple.s3.amazonaws.com/", "fields": {"key": arguments["Key"]}}


class FauxSSM:
    def __init__(self):
        self.lectures = 0

    def get_parameter(self, Name, WithDecryption):
        self.lectures += 1
        return {"Parameter": {"Value": CODE}}


def charger_module():
    s3, ssm = FauxS3(), FauxSSM()
    faux_boto3 = types.ModuleType("boto3")
    faux_boto3.client = lambda nom, **_: s3 if nom == "s3" else ssm
    faux_botocore = types.ModuleType("botocore")
    faux_config = types.ModuleType("botocore.config")
    faux_config.Config = lambda **_: None
    sys.modules.update({"boto3": faux_boto3, "botocore": faux_botocore, "botocore.config": faux_config})

    os.environ["BUCKET"] = "jaay-photos-test"
    chemin = str(RACINE / "lambdas" / "depot")
    sys.path.insert(0, chemin)
    sys.modules.pop("app", None)
    module = importlib.import_module("app")
    sys.path.remove(chemin)
    return module, s3, ssm


def appeler(app, corps=None, code=CODE, methode="POST"):
    event = {
        "requestContext": {"http": {"method": methode}},
        "headers": {"x-code-vendeuse": code} if code is not None else {},
        "body": json.dumps(corps if corps is not None else {"vendeuse": "awa", "format_vocal": "webm"}),
    }
    reponse = app.handler(event, None)
    return reponse["statusCode"], json.loads(reponse["body"])


class TestDepot(unittest.TestCase):

    def setUp(self):
        self.app, self.s3, self.ssm = charger_module()

    def test_refuse_un_mauvais_code(self):
        code, _ = appeler(self.app, code="mauvais")
        self.assertEqual(code, 403)
        self.assertEqual(self.s3.appels, [])

    def test_refuse_l_absence_de_code(self):
        code, _ = appeler(self.app, code=None)
        self.assertEqual(code, 403)

    def test_delivre_deux_autorisations_sous_entrees_avec_le_meme_id(self):
        code, corps = appeler(self.app)
        self.assertEqual(code, 200)
        photo, vocal = [a["Key"] for a in self.s3.appels]
        self.assertEqual(photo, f"entrees/photos/awa/{corps['id']}.jpg")
        self.assertEqual(vocal, f"entrees/vocaux/awa/{corps['id']}.webm")

    def test_limite_la_taille_le_type_et_la_duree(self):
        appeler(self.app, {"vendeuse": "awa", "format_vocal": "mp4"})
        photo, vocal = self.s3.appels
        self.assertIn(["content-length-range", 1, 5 * 1024 * 1024], photo["Conditions"])
        self.assertIn({"Content-Type": "image/jpeg"}, photo["Conditions"])
        self.assertIn({"Content-Type": "audio/mp4"}, vocal["Conditions"])
        self.assertEqual(photo["ExpiresIn"], 300)

    def test_refuse_un_nom_de_vendeuse_qui_sortirait_du_prefixe(self):
        for nom in ("../photos", "awa/x", "", "a" * 31, "Awa Diop"):
            code, _ = appeler(self.app, {"vendeuse": nom})
            self.assertEqual(code, 400, nom)

    def test_refuse_un_format_de_vocal_inconnu(self):
        code, _ = appeler(self.app, {"vendeuse": "awa", "format_vocal": "exe"})
        self.assertEqual(code, 400)

    def test_lit_le_code_une_seule_fois(self):
        appeler(self.app)
        appeler(self.app)
        self.assertEqual(self.ssm.lectures, 1)

    def test_refuse_les_autres_methodes(self):
        code, _ = appeler(self.app, methode="GET")
        self.assertEqual(code, 405)


if __name__ == "__main__":
    unittest.main()
