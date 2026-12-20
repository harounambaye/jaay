"""Tests locaux de jaay-transcription et jaay-extraction, sans AWS.

Lancer depuis la racine du dépôt :  python -m unittest tests.test_voix -v
"""

import importlib
import io
import json
import os
import sys
import types
import unittest
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


class MauvaiseDemande(Exception):
    pass


class FauxTranscribe:
    def __init__(self, refuser_vocabulaire=False):
        self.exceptions = types.SimpleNamespace(BadRequestException=MauvaiseDemande)
        self.taches = []
        self.refuser_vocabulaire = refuser_vocabulaire

    def start_transcription_job(self, **arguments):
        if self.refuser_vocabulaire and "Settings" in arguments:
            raise MauvaiseDemande("The requested vocabulary couldn't be found.")
        self.taches.append(arguments)

    def get_transcription_job(self, TranscriptionJobName):
        return {"TranscriptionJob": {"FailureReason": "The media format is not supported."}}


class FauxS3:
    def __init__(self, texte):
        self.texte = texte

    def get_object(self, Bucket, Key):
        corps = {"results": {"transcripts": [{"transcript": self.texte}]}}
        return {"Body": io.BytesIO(json.dumps(corps).encode())}


class FausseTable:
    def __init__(self):
        self.mises_a_jour = []

    def update_item(self, **arguments):
        self.mises_a_jour.append(arguments)


def charger(dossier, clients, table=None):
    faux_boto3 = types.ModuleType("boto3")
    faux_boto3.client = lambda nom, **_: clients[nom]
    faux_boto3.resource = lambda nom: types.SimpleNamespace(Table=lambda _: table)
    sys.modules["boto3"] = faux_boto3
    os.environ.update({"TABLE": "jaay-produits", "BUCKET": "jaay-photos-test", "VOCABULAIRE": "jaay-marche"})
    chemin = str(RACINE / "lambdas" / dossier)
    sys.path.insert(0, chemin)
    for nom in ("app", "regles"):
        sys.modules.pop(nom, None)
    module = importlib.import_module("app")
    sys.path.remove(chemin)
    return module


def evenement_s3(cle):
    return {"detail": {"bucket": {"name": "jaay-photos-test"}, "object": {"key": cle}}}


def evenement_transcribe(nom, etat="COMPLETED"):
    return {"detail": {"TranscriptionJobName": nom, "TranscriptionJobStatus": etat}}


class TestTranscription(unittest.TestCase):

    def test_lance_la_tache_en_francais_avec_le_vocabulaire(self):
        transcribe = FauxTranscribe()
        app = charger("transcription", {"transcribe": transcribe})
        app.handler(evenement_s3("entrees/vocaux/awa/abc123.webm"), None)
        tache = transcribe.taches[0]
        self.assertEqual(tache["LanguageCode"], "fr-FR")
        self.assertEqual(tache["MediaFormat"], "webm")
        self.assertEqual(tache["OutputKey"], "transcriptions/abc123.json")
        self.assertEqual(tache["Settings"], {"VocabularyName": "jaay-marche"})
        self.assertTrue(tache["TranscriptionJobName"].startswith("jaay.abc123."))

    def test_m4a_de_l_iphone_devient_mp4(self):
        transcribe = FauxTranscribe()
        app = charger("transcription", {"transcribe": transcribe})
        app.handler(evenement_s3("entrees/vocaux/awa/abc123.m4a"), None)
        self.assertEqual(transcribe.taches[0]["MediaFormat"], "mp4")

    def test_sans_vocabulaire_s_il_n_existe_pas_encore(self):
        transcribe = FauxTranscribe(refuser_vocabulaire=True)
        app = charger("transcription", {"transcribe": transcribe})
        app.handler(evenement_s3("entrees/vocaux/awa/abc123.mp3"), None)
        self.assertNotIn("Settings", transcribe.taches[0])

    def test_ignore_une_cle_inattendue(self):
        transcribe = FauxTranscribe()
        app = charger("transcription", {"transcribe": transcribe})
        app.handler(evenement_s3("entrees/vocaux/abc123.exe"), None)
        self.assertEqual(transcribe.taches, [])


class TestExtraction(unittest.TestCase):

    def test_complete_le_brouillon_sans_ecraser_le_statut(self):
        table = FausseTable()
        app = charger("extraction", {"s3": FauxS3("Mangues de Casamance, mille francs le kilo."),
                                     "transcribe": FauxTranscribe()}, table)
        app.handler(evenement_transcribe("jaay.abc123.1734650000"), None)
        maj = table.mises_a_jour[0]
        self.assertEqual(maj["Key"], {"id": "abc123"})
        self.assertIn("#s = if_not_exists(#s, :b)", maj["UpdateExpression"])
        champs = {maj["ExpressionAttributeNames"][n]: maj["ExpressionAttributeValues"][":v" + n[2:]]
                  for n in maj["ExpressionAttributeNames"] if n.startswith("#c")}
        self.assertEqual(champs["prix"], 1000)
        self.assertEqual(champs["unite"], "kilo")
        self.assertEqual(champs["produit"], "Mangues de casamance")

    def test_un_prix_douteux_n_est_pas_ecrit(self):
        table = FausseTable()
        app = charger("extraction", {"s3": FauxS3("Mangues de Casamance"), "transcribe": FauxTranscribe()}, table)
        app.handler(evenement_transcribe("jaay.abc123.1"), None)
        self.assertNotIn("prix", table.mises_a_jour[0]["ExpressionAttributeNames"].values())

    def test_echec_de_transcription(self):
        table = FausseTable()
        app = charger("extraction", {"s3": FauxS3(""), "transcribe": FauxTranscribe()}, table)
        app.handler(evenement_transcribe("jaay.abc123.1", etat="FAILED"), None)
        self.assertIn("transcription_erreur", table.mises_a_jour[0]["ExpressionAttributeNames"].values())

    def test_ignore_une_tache_etrangere(self):
        table = FausseTable()
        app = charger("extraction", {"s3": FauxS3(""), "transcribe": FauxTranscribe()}, table)
        app.handler(evenement_transcribe("autre-tache"), None)
        self.assertEqual(table.mises_a_jour, [])


if __name__ == "__main__":
    unittest.main()
