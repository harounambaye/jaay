import json
import os
from decimal import Decimal

import boto3

rekognition = boto3.client("rekognition")
table = boto3.resource("dynamodb").Table(os.environ.get("TABLE", "jaay-produits"))

# Table des rayons et seuil choisi
with open(os.path.join(os.path.dirname(__file__), "rayons.json"), encoding="utf-8") as f:
    CONFIG = json.load(f)


def choisir_rayon(etiquettes):
    # Les etiquettes arrivent de la plus sure a la moins sure
    for etiquette in etiquettes:
        for rayon in CONFIG["rayons"]:
            if etiquette["Name"] in rayon["etiquettes"]:
                return rayon["id"], etiquette["Confidence"]
    return None, 0


def handler(event, context):
    bucket = event["detail"]["bucket"]["name"]
    cle = event["detail"]["object"]["key"]  # entrees/photos/<vendeuse>/<id>.jpg
    vendeuse, fichier = cle.split("/")[-2:]
    identifiant = fichier.rsplit(".", 1)[0]
    image = {"S3Object": {"Bucket": bucket, "Name": cle}}

    etiquettes = rekognition.detect_labels(
        Image=image, MinConfidence=CONFIG["seuil_confiance"]
    )["Labels"]
    alertes = rekognition.detect_moderation_labels(Image=image)["ModerationLabels"]
    rayon, confiance = choisir_rayon(etiquettes)

    valeurs = {
        ":v": vendeuse,
        ":p": cle,
        ":r": rayon or "",
        ":e": [e["Name"] for e in etiquettes],
        ":c": Decimal(str(round(confiance, 2))),
    }

    # Photo douteuse : signale. Sinon : brouillon, sans ecraser un statut existant
    if rayon is None or alertes:
        statut = "#s = :s"
        valeurs[":s"] = "signale"
    else:
        statut = "#s = if_not_exists(#s, :s)"
        valeurs[":s"] = "brouillon"

    # update_item ne touche que nos champs : le travail du vocal est conserve
    table.update_item(
        Key={"id": identifiant},
        UpdateExpression="SET vendeuse = :v, photo = :p, rayon = :r, "
        "etiquettes = :e, confiance = :c, " + statut,
        ExpressionAttributeNames={"#s": "statut"},
        ExpressionAttributeValues=valeurs,
    )
    return {"id": identifiant, "rayon": rayon}