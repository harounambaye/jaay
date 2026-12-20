"""jaay-extraction : lit la transcription terminée et complète le brouillon du produit.

Déclenchée par EventBridge quand une tâche Transcribe jaay.<id>.<horodatage> se termine,
en succès ou en échec. Écrit seulement ses champs (transcription, produit, prix, unite),
avec UpdateItem : le travail de jaay-vision est conservé, dans n'importe quel ordre.
"""

import json
import logging
import os

import boto3

from regles import extraire

TABLE = os.environ["TABLE"]
BUCKET = os.environ["BUCKET"]

journal = logging.getLogger()
journal.setLevel(logging.INFO)

s3 = boto3.client("s3")
transcribe = boto3.client("transcribe")
table = boto3.resource("dynamodb").Table(TABLE)


def _identifiant(nom_tache):
    morceaux = nom_tache.split(".")
    return morceaux[1] if len(morceaux) == 3 and morceaux[0] == "jaay" else None


def _lire_transcription(identifiant):
    objet = s3.get_object(Bucket=BUCKET, Key=f"transcriptions/{identifiant}.json")
    donnees = json.loads(objet["Body"].read())
    return " ".join(t["transcript"] for t in donnees["results"]["transcripts"]).strip()


def _mettre_a_jour(identifiant, champs):
    """SET sur nos seuls champs ; le statut brouillon n'est posé que s'il n'existe pas."""
    noms = {"#s": "statut"}
    valeurs = {":b": "brouillon"}
    morceaux = ["#s = if_not_exists(#s, :b)"]
    for i, (champ, valeur) in enumerate(champs.items()):
        noms[f"#c{i}"] = champ
        valeurs[f":v{i}"] = valeur
        morceaux.append(f"#c{i} = :v{i}")
    table.update_item(
        Key={"id": identifiant},
        UpdateExpression="SET " + ", ".join(morceaux),
        ExpressionAttributeNames=noms,
        ExpressionAttributeValues=valeurs,
    )


def handler(event, context):
    nom = event["detail"]["TranscriptionJobName"]
    etat = event["detail"]["TranscriptionJobStatus"]
    identifiant = _identifiant(nom)
    if not identifiant:
        return {"ignore": nom}

    if etat == "FAILED":
        tache = transcribe.get_transcription_job(TranscriptionJobName=nom)["TranscriptionJob"]
        raison = tache.get("FailureReason", "inconnue")[:300]
        _mettre_a_jour(identifiant, {"transcription_erreur": raison})
        journal.warning(json.dumps({"evenement": "transcription_echouee", "id": identifiant, "raison": raison}))
        return {"id": identifiant, "etat": etat}

    texte = _lire_transcription(identifiant)
    resultat = extraire(texte)

    # Un champ douteux reste vide : la vendeuse le complétera sur la page de validation.
    champs = {"transcription": texte}
    champs.update({cle: valeur for cle, valeur in resultat.items() if valeur is not None})
    _mettre_a_jour(identifiant, champs)

    journal.info(json.dumps({"evenement": "extraction", "id": identifiant, "texte": texte,
                             **{k: resultat[k] for k in ("produit", "prix", "unite")}}, ensure_ascii=False))
    return {"id": identifiant, **resultat}
