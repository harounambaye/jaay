"""Tests locaux de jaay-coulisses, sans AWS : CloudWatch est remplacé par un faux.

Lancer depuis la racine du dépôt :  python -m unittest tests.test_coulisses -v
"""

import importlib
import json
import sys
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MAINTENANT = datetime(2026, 12, 21, 10, 7, 30, tzinfo=timezone.utc)
TRANCHE = datetime(2026, 12, 21, 10, 5, tzinfo=timezone.utc)  # début de la tranche en cours


class FauxCloudWatch:
    """Renvoie des points pour jaay-vision seulement, et compte les appels."""

    def __init__(self, panne=False):
        self.appels = []
        self.panne = panne

    def get_metric_statistics(self, **arguments):
        if self.panne:
            raise RuntimeError("CloudWatch indisponible")
        self.appels.append(arguments)
        fonction = arguments["Dimensions"][0]["Value"]
        if fonction != "jaay-vision":
            return {"Datapoints": []}
        metrique = arguments["MetricName"]
        if metrique == "Invocations":
            return {"Datapoints": [
                {"Timestamp": TRANCHE, "Sum": 3.0},
                {"Timestamp": TRANCHE - timedelta(minutes=10), "Sum": 2.0},
                {"Timestamp": TRANCHE - timedelta(hours=5), "Sum": 5.0},  # hors des 2 heures de la série
            ]}
        if metrique == "Errors":
            return {"Datapoints": [{"Timestamp": TRANCHE, "Sum": 1.0}]}
        return {"Datapoints": [{"Timestamp": TRANCHE, "Sum": 3000.0, "SampleCount": 10.0}]}


def charger_module(client):
    faux_boto3 = types.ModuleType("boto3")
    faux_boto3.client = lambda nom: client
    sys.modules["boto3"] = faux_boto3
    sys.path.insert(0, str(RACINE / "lambdas" / "coulisses"))
    try:
        sys.modules.pop("app", None)
        return importlib.import_module("app")
    finally:
        sys.path.pop(0)


class TestCoulisses(unittest.TestCase):
    def test_resume_d_une_fonction(self):
        module = charger_module(FauxCloudWatch())
        corps = module.mesurer(MAINTENANT)
        vision = next(f for f in corps["fonctions"] if f["nom"] == "jaay-vision")
        self.assertEqual(vision["appels"], 10)
        self.assertEqual(vision["erreurs"], 1)
        self.assertEqual(vision["duree_ms"], 300)
        self.assertEqual(len(vision["serie"]), 24)
        self.assertEqual(vision["serie"][-1], 3)   # tranche en cours
        self.assertEqual(vision["serie"][-3], 2)   # 10 minutes avant
        self.assertEqual(sum(vision["serie"]), 5)  # le point d'il y a 5 heures n'y est pas
        self.assertEqual(vision["dernier_appel"], TRANCHE.isoformat())

    def test_fonction_sans_activite(self):
        module = charger_module(FauxCloudWatch())
        corps = module.mesurer(MAINTENANT)
        depot = corps["fonctions"][0]
        self.assertEqual(depot["nom"], "jaay-depot")
        self.assertEqual((depot["appels"], depot["erreurs"], depot["duree_ms"], depot["dernier_appel"]), (0, 0, None, None))
        self.assertEqual(corps["totaux"], {"appels": 10, "erreurs": 1, "duree_ms": 300})

    def test_seulement_getmetricstatistics_sur_24_heures(self):
        client = FauxCloudWatch()
        module = charger_module(client)
        module.mesurer(MAINTENANT)
        self.assertEqual(len(client.appels), 8 * 3)
        premier = client.appels[0]
        self.assertEqual(premier["Namespace"], "AWS/Lambda")
        self.assertEqual(premier["Period"], 300)
        self.assertLessEqual(MAINTENANT - premier["StartTime"], timedelta(hours=24, minutes=5))

    def test_cache_de_60_secondes(self):
        client = FauxCloudWatch()
        module = charger_module(client)
        evenement = {"requestContext": {"http": {"method": "GET"}}}
        premiere = module.handler(evenement, None)
        module.handler(evenement, None)
        self.assertEqual(premiere["statusCode"], 200)
        self.assertEqual(len(client.appels), 24)  # le second appel vient du cache
        self.assertIn("fonctions", json.loads(premiere["body"]))

    def test_panne_et_methode(self):
        module = charger_module(FauxCloudWatch(panne=True))
        self.assertEqual(module.handler({"requestContext": {"http": {"method": "GET"}}}, None)["statusCode"], 503)
        self.assertEqual(module.handler({"requestContext": {"http": {"method": "POST"}}}, None)["statusCode"], 405)


if __name__ == "__main__":
    unittest.main()
