"""jaay-catalogue : renvoie en JSON les produits publiés.

Appel : GET <url>            tous les produits publiés
        GET <url>?rayon=epices  un seul rayon
"""

import json
import logging
import os
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

TABLE = os.environ["TABLE"]
INDEX = os.environ.get("INDEX", "statut-index")
BASE_PHOTOS = os.environ.get("BASE_PHOTOS", "").rstrip("/")

RAYONS = {"fruits-legumes", "epices", "tissus", "artisanat", "cosmetiques"}

# Les seuls champs montrés au public. Les étiquettes, la confiance et la
# transcription restent internes.
CHAMPS_PUBLICS = ("id", "vendeuse", "produit", "prix", "unite", "rayon", "description")

journal = logging.getLogger()
journal.setLevel(logging.INFO)

table = boto3.resource("dynamodb").Table(TABLE)


def _nombre(valeur):
    """DynamoDB renvoie les nombres en Decimal, que json ne sait pas écrire."""
    if isinstance(valeur, Decimal):
        return int(valeur) if valeur == valeur.to_integral_value() else float(valeur)
    return valeur


def _fiche(item):
    fiche = {champ: _nombre(item[champ]) for champ in CHAMPS_PUBLICS if champ in item}
    fiche["photo_url"] = f"{BASE_PHOTOS}/photos/{item['id']}.jpg" if BASE_PHOTOS else None
    return fiche


def lire_publies():
    """Lit tous les produits publiés par l'index, page après page."""
    produits = []
    arguments = {"IndexName": INDEX, "KeyConditionExpression": Key("statut").eq("publie")}
    while True:
        page = table.query(**arguments)
        produits.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return produits
        arguments["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def _reponse(code, corps, cache=False):
    entetes = {"Content-Type": "application/json; charset=utf-8"}
    if cache:
        entetes["Cache-Control"] = "public, max-age=30"
    return {
        "statusCode": code,
        "headers": entetes,
        "body": json.dumps(corps, ensure_ascii=False),
    }


def handler(event, context):
    methode = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    if methode != "GET":
        return _reponse(405, {"erreur": "Seule la méthode GET est acceptée."})

    rayon = (event.get("queryStringParameters") or {}).get("rayon")
    if rayon and rayon not in RAYONS:
        return _reponse(400, {"erreur": f"Rayon inconnu : {rayon}", "rayons": sorted(RAYONS)})

    try:
        produits = [_fiche(item) for item in lire_publies()]
    except Exception:
        journal.exception("Lecture du catalogue impossible")
        return _reponse(500, {"erreur": "Le catalogue est momentanément indisponible."})

    if rayon:
        produits = [p for p in produits if p.get("rayon") == rayon]
    produits.sort(key=lambda p: (p.get("rayon", ""), p.get("produit", "")))

    journal.info(json.dumps({"evenement": "catalogue", "rayon": rayon, "nombre": len(produits)}))
    return _reponse(200, {"nombre": len(produits), "produits": produits}, cache=True)
