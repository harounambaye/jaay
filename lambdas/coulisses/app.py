"""jaay-coulisses : l'activité des fonctions de Jaay, lue dans CloudWatch.

Appel : GET <url>

Réponse : {"maj": "...", "fenetre_heures": 24, "pas_minutes": 5,
           "totaux": {"appels", "erreurs", "duree_ms"},
           "fonctions": [{"nom", "role", "appels", "erreurs", "duree_ms",
                          "dernier_appel", "serie"}]}

« serie » compte les appels par tranche de 5 minutes sur les 2 dernières heures.

Pourquoi c'est gratuit :
- Lambda envoie d'office ses métriques (appels, erreurs, durée) à CloudWatch.
- GetMetricStatistics fait partie du million de requêtes API CloudWatch offertes
  chaque mois. GetMetricData, lui, est payant : on ne l'utilise pas.
- La réponse reste 60 secondes en mémoire : au plus 24 requêtes par minute.
"""

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import boto3

# Dans l'ordre du fil rouge
FONCTIONS = [
    ("jaay-depot", "Dépôt"),
    ("jaay-vision", "Photo → rayon"),
    ("jaay-transcription", "Vocal → texte"),
    ("jaay-extraction", "Nom, prix, unité"),
    ("jaay-redaction", "Description"),
    ("jaay-validation", "Validation"),
    ("jaay-catalogue", "Catalogue"),
    ("jaay-assistant", "Assistant Awa"),
]
METRIQUES = {
    "Invocations": ["Sum"],
    "Errors": ["Sum"],
    "Duration": ["Sum", "SampleCount"],
}
FENETRE = timedelta(hours=24)
PAS = 300           # secondes : une tranche de 5 minutes
TRANCHES = 24       # 24 tranches de 5 minutes = 2 heures
DUREE_CACHE = 60    # secondes

journal = logging.getLogger()
journal.setLevel(logging.INFO)

cloudwatch = boto3.client("cloudwatch")
_cache = {"expire": 0.0, "corps": None}


def _arrondir(instant):
    """Ramène un instant au début de sa tranche de 5 minutes."""
    secondes = int(instant.timestamp()) // PAS * PAS
    return datetime.fromtimestamp(secondes, tz=timezone.utc)


def _lire(fonction, metrique, debut, fin):
    """Une requête GetMetricStatistics pour une métrique d'une fonction."""
    reponse = cloudwatch.get_metric_statistics(
        Namespace="AWS/Lambda",
        MetricName=metrique,
        Dimensions=[{"Name": "FunctionName", "Value": fonction}],
        StartTime=debut,
        EndTime=fin,
        Period=PAS,
        Statistics=METRIQUES[metrique],
    )
    return fonction, metrique, reponse.get("Datapoints", [])


def _cle(point):
    return int(point["Timestamp"].timestamp())


def resumer(fonction, role, points, maintenant):
    """Transforme les points CloudWatch d'une fonction en résumé pour la page."""
    appels = {_cle(p): p.get("Sum", 0) for p in points.get("Invocations", [])}
    erreurs = sum(p.get("Sum", 0) for p in points.get("Errors", []))
    duree_totale = sum(p.get("Sum", 0) for p in points.get("Duration", []))
    mesures = sum(p.get("SampleCount", 0) for p in points.get("Duration", []))

    derniere = _arrondir(maintenant)
    serie = [
        int(appels.get(int((derniere - timedelta(seconds=PAS * i)).timestamp()), 0))
        for i in range(TRANCHES - 1, -1, -1)
    ]
    actifs = [t for t, n in appels.items() if n > 0]
    dernier_appel = (
        datetime.fromtimestamp(max(actifs), tz=timezone.utc).isoformat() if actifs else None
    )
    return {
        "nom": fonction,
        "role": role,
        "appels": int(sum(appels.values())),
        "erreurs": int(erreurs),
        "duree_ms": round(duree_totale / mesures) if mesures else None,
        "dernier_appel": dernier_appel,
        "serie": serie,
    }


def mesurer(maintenant=None):
    maintenant = maintenant or datetime.now(timezone.utc)
    debut = _arrondir(maintenant - FENETRE)
    taches = [(f, m) for f, _ in FONCTIONS for m in METRIQUES]

    points = {f: {} for f, _ in FONCTIONS}
    with ThreadPoolExecutor(max_workers=8) as groupe:
        for fonction, metrique, donnees in groupe.map(lambda t: _lire(t[0], t[1], debut, maintenant), taches):
            points[fonction][metrique] = donnees

    fonctions = [resumer(f, role, points[f], maintenant) for f, role in FONCTIONS]
    appels = sum(f["appels"] for f in fonctions)
    duree = sum((f["duree_ms"] or 0) * f["appels"] for f in fonctions)
    return {
        "maj": maintenant.isoformat(),
        "fenetre_heures": int(FENETRE.total_seconds() // 3600),
        "pas_minutes": PAS // 60,
        "totaux": {
            "appels": appels,
            "erreurs": sum(f["erreurs"] for f in fonctions),
            "duree_ms": round(duree / appels) if appels else None,
        },
        "fonctions": fonctions,
    }


def _reponse(code, corps):
    return {
        "statusCode": code,
        "headers": {"Content-Type": "application/json; charset=utf-8", "Cache-Control": "public, max-age=30"},
        "body": json.dumps(corps, ensure_ascii=False),
    }


def handler(event, context):
    methode = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    if methode != "GET":
        return _reponse(405, {"erreur": "Seule la méthode GET est acceptée."})

    if _cache["corps"] is None or time.time() >= _cache["expire"]:
        try:
            _cache["corps"] = mesurer()
            _cache["expire"] = time.time() + DUREE_CACHE
        except Exception:
            journal.exception("Lecture de CloudWatch impossible")
            return _reponse(503, {"erreur": "Les coulisses sont momentanément indisponibles."})

    corps = _cache["corps"]
    journal.info(json.dumps({"evenement": "coulisses", "appels": corps["totaux"]["appels"]}))
    return _reponse(200, corps)
