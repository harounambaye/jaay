"""jaay-transcription : lance une tâche Transcribe pour chaque vocal déposé.

Déclenchée par EventBridge : objet créé sous entrees/vocaux/<vendeuse>/<id>.<extension>.
La tâche s'appelle jaay.<id>.<horodatage> et écrit transcriptions/<id>.json.
Sa fin déclenche jaay-extraction.
"""

import json
import logging
import os
import time
import urllib.parse

import boto3

VOCABULAIRE = os.environ.get("VOCABULAIRE", "")
LANGUE = "fr-FR"
FORMATS = {"webm": "webm", "mp4": "mp4", "m4a": "mp4", "ogg": "ogg", "mp3": "mp3",
           "wav": "wav", "flac": "flac", "amr": "amr"}

journal = logging.getLogger()
journal.setLevel(logging.INFO)
transcribe = boto3.client("transcribe")


def _demarrer(nom, bucket, cle, identifiant, format_media, avec_vocabulaire):
    arguments = {
        "TranscriptionJobName": nom,
        "LanguageCode": LANGUE,
        "MediaFormat": format_media,
        "Media": {"MediaFileUri": f"s3://{bucket}/{cle}"},
        "OutputBucketName": bucket,
        "OutputKey": f"transcriptions/{identifiant}.json",
        "Tags": [{"Key": "Projet", "Value": "jaay"}],
    }
    if avec_vocabulaire:
        arguments["Settings"] = {"VocabularyName": VOCABULAIRE}
    transcribe.start_transcription_job(**arguments)


def handler(event, context):
    bucket = event["detail"]["bucket"]["name"]
    cle = urllib.parse.unquote_plus(event["detail"]["object"]["key"])
    morceaux = cle.split("/")                     # entrees/vocaux/<vendeuse>/<id>.<ext>
    if len(morceaux) != 4 or morceaux[:2] != ["entrees", "vocaux"]:
        journal.warning(json.dumps({"evenement": "cle_ignoree", "cle": cle}))
        return {"ignore": cle}
    identifiant, _, extension = morceaux[3].rpartition(".")
    format_media = FORMATS.get(extension.lower())
    if not identifiant or not format_media:
        journal.warning(json.dumps({"evenement": "format_ignore", "cle": cle}))
        return {"ignore": cle}

    nom = f"jaay.{identifiant}.{int(time.time())}"
    try:
        _demarrer(nom, bucket, cle, identifiant, format_media, avec_vocabulaire=bool(VOCABULAIRE))
        vocabulaire = VOCABULAIRE or None
    except transcribe.exceptions.BadRequestException as erreur:
        # Vocabulaire absent ou pas encore prêt : on transcrit quand même, sans lui.
        if not VOCABULAIRE or "ocabular" not in str(erreur):
            raise
        journal.warning(json.dumps({"evenement": "sans_vocabulaire", "raison": str(erreur)[:200]}))
        _demarrer(nom, bucket, cle, identifiant, format_media, avec_vocabulaire=False)
        vocabulaire = None

    journal.info(json.dumps({"evenement": "transcription_lancee", "id": identifiant,
                             "tache": nom, "format": format_media, "vocabulaire": vocabulaire}))
    return {"tache": nom}
