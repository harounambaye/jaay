import hmac
import json
import os

import boto3
from boto3.dynamodb.conditions import Key

table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
s3 = boto3.client("s3")
ssm = boto3.client("ssm")
BUCKET = os.environ["BUCKET"]
RAYONS = {"fruits-legumes", "epices", "tissus", "artisanat", "cosmetiques"}


def reponse(code, corps):
    return {"statusCode": code, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(corps, ensure_ascii=False, default=int)}


def code_valide(recu):
    attendu = ssm.get_parameter(Name="/jaay/code-vendeuse",
                                WithDecryption=True)["Parameter"]["Value"]
    return hmac.compare_digest(recu.encode(), attendu.encode())


def lister():
    produits = []
    for statut in ("brouillon", "signale"):
        page = table.query(IndexName="statut-index",
                           KeyConditionExpression=Key("statut").eq(statut))
        for p in page["Items"]:
            if "photo" in p:  # lien temporaire pour voir la photo privee
                p["photo_url"] = s3.generate_presigned_url(
                    "get_object", Params={"Bucket": BUCKET, "Key": p["photo"]},
                    ExpiresIn=300)
            produits.append(p)
    return reponse(200, {"produits": produits})


def publier(corps):
    identifiant = corps.get("id")
    nom = str(corps.get("produit", "")).strip()
    unite = str(corps.get("unite", "")).strip()
    prix = corps.get("prix")
    rayon = corps.get("rayon")
    if not (identifiant and nom and unite and isinstance(prix, int)
            and prix > 0 and rayon in RAYONS):
        return reponse(400, {"erreur": "Nom, prix, unité et rayon obligatoires."})

    item = table.get_item(Key={"id": identifiant}).get("Item")
    if not item or "photo" not in item:
        return reponse(404, {"erreur": "Produit ou photo introuvable."})

    # La photo devient visible seulement maintenant
    s3.copy_object(Bucket=BUCKET, Key=f"photos/{identifiant}.jpg",
                   CopySource={"Bucket": BUCKET, "Key": item["photo"]})
    table.update_item(
        Key={"id": identifiant},
        UpdateExpression="SET produit = :n, prix = :p, unite = :u, rayon = :r, "
                         "description = :d, #s = :s",
        ExpressionAttributeNames={"#s": "statut"},
        ExpressionAttributeValues={
            ":n": nom, ":p": prix, ":u": unite, ":r": rayon,
            ":d": str(corps.get("description", "")).strip(), ":s": "publie"},
    )
    return reponse(200, {"id": identifiant, "statut": "publie"})


def handler(event, context):
    if not code_valide(event.get("headers", {}).get("x-code-vendeuse", "")):
        return reponse(403, {"erreur": "Code vendeuse refusé."})
    methode = event["requestContext"]["http"]["method"]
    if methode == "GET":
        return lister()
    if methode == "PUT":
        try:
            corps = json.loads(event.get("body") or "{}")
        except ValueError:
            return reponse(400, {"erreur": "Données illisibles."})
        return publier(corps)
    return reponse(405, {"erreur": "Méthode refusée."})