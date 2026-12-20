"""jaay-depot : vérifie le code vendeuse et renvoie deux autorisations de dépôt.

Appel :  POST <url>
         en-tête  x-code-vendeuse: <code>
         corps    {"vendeuse": "awa", "format_vocal": "webm"}

Réponse : {"id": "...", "photo": {"url": ..., "fields": {...}}, "vocal": {...}}
La page envoie chaque fichier par un formulaire POST vers "url", avec "fields"
puis le fichier dans le champ "file".
"""

import hmac
import json
import logging
import os
import re
import uuid

import boto3
from botocore.config import Config

BUCKET = os.environ["BUCKET"]
PARAMETRE_CODE = os.environ.get("PARAMETRE_CODE", "/jaay/code-vendeuse")

DUREE = 300                      # Autorisation valable 5 minutes.
TAILLE_MAX = 5 * 1024 * 1024     # 5 Mo par fichier, pour protéger le budget.

# Formats des vocaux : Android enregistre en webm, iPhone en mp4 (m4a).
# Tous sont acceptés par Transcribe.
FORMATS_VOCAL = {
    "webm": "audio/webm",
    "mp4": "audio/mp4",
    "m4a": "audio/mp4",
    "ogg": "audio/ogg",
    "mp3": "audio/mpeg",
    "wav": "audio/wav",
}
VENDEUSE_VALIDE = re.compile(r"^[a-z0-9-]{1,30}$")

journal = logging.getLogger()
journal.setLevel(logging.INFO)

s3 = boto3.client("s3", config=Config(signature_version="s3v4"))
ssm = boto3.client("ssm")
_code_en_cache = None


def _code_attendu():
    """Lit le code une fois par démarrage de la fonction, pas à chaque appel."""
    global _code_en_cache
    if _code_en_cache is None:
        _code_en_cache = ssm.get_parameter(Name=PARAMETRE_CODE, WithDecryption=True)["Parameter"]["Value"]
    return _code_en_cache


def _reponse(code, corps):
    return {
        "statusCode": code,
        "headers": {"Content-Type": "application/json; charset=utf-8"},
        "body": json.dumps(corps, ensure_ascii=False),
    }


def _autorisation(cle, type_contenu):
    """Autorisation de dépôt pour une seule clé, un seul type et 5 Mo au plus."""
    return s3.generate_presigned_post(
        Bucket=BUCKET,
        Key=cle,
        Fields={"Content-Type": type_contenu},
        Conditions=[
            {"Content-Type": type_contenu},
            ["content-length-range", 1, TAILLE_MAX],
        ],
        ExpiresIn=DUREE,
    )


def handler(event, context):
    methode = event.get("requestContext", {}).get("http", {}).get("method", "")
    if methode != "POST":
        return _reponse(405, {"erreur": "Seule la méthode POST est acceptée."})

    recu = (event.get("headers") or {}).get("x-code-vendeuse", "")
    if not hmac.compare_digest(recu.encode(), _code_attendu().encode()):
        journal.warning(json.dumps({"evenement": "code_refuse"}))
        return _reponse(403, {"erreur": "Code vendeuse refusé."})

    try:
        corps = json.loads(event.get("body") or "{}")
    except ValueError:
        return _reponse(400, {"erreur": "Données illisibles."})

    vendeuse = str(corps.get("vendeuse", "")).strip().lower()
    format_vocal = str(corps.get("format_vocal", "webm")).strip().lower()
    if not VENDEUSE_VALIDE.match(vendeuse):
        return _reponse(400, {"erreur": "Nom de vendeuse invalide : lettres minuscules, chiffres et tirets."})
    if format_vocal not in FORMATS_VOCAL:
        return _reponse(400, {"erreur": "Format de vocal non pris en charge.", "formats": sorted(FORMATS_VOCAL)})

    identifiant = uuid.uuid4().hex[:12]
    photo = _autorisation(f"entrees/photos/{vendeuse}/{identifiant}.jpg", "image/jpeg")
    vocal = _autorisation(f"entrees/vocaux/{vendeuse}/{identifiant}.{format_vocal}", FORMATS_VOCAL[format_vocal])

    journal.info(json.dumps({"evenement": "depot_autorise", "id": identifiant, "vendeuse": vendeuse}))
    return _reponse(200, {"id": identifiant, "expire_dans": DUREE, "photo": photo, "vocal": vocal})
