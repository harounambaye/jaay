"""Mesure de la reconnaissance des photos (PA5).

Chaque photo de donnees/photos-test/ passe une seule fois dans Amazon Rekognition (DetectLabels à 50 %
et DetectModerationLabels). Le choix du rayon est ensuite simulé pour plusieurs seuils, avec la même
règle que lambdas/vision/app.py : la première étiquette, de la plus sûre à la moins sûre, qui figure
dans un rayon de lambdas/vision/rayons.json.

Usage (racine du dépôt, après aws login) :
    python scripts/mesurer_vision.py              # interroge Rekognition, garde les étiquettes
    python scripts/mesurer_vision.py --hors-ligne # rejoue sur les étiquettes gardées, sans appel payant
Coût d'un passage complet : 11 photos x 2 appels x 0,001 $ = 0,022 $.
"""
import csv
import json
import os
import subprocess
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PHOTOS = os.path.join(RACINE, "donnees", "photos-test")
ATTENDUS = os.path.join(RACINE, "donnees", "attendus-photos.csv")
GARDEES = os.path.join(PHOTOS, "etiquettes.json")
RAYONS = os.path.join(RACINE, "lambdas", "vision", "rayons.json")
SEUILS = (60, 70, 80)


def rekognition(action, chemin):
    sortie = subprocess.run(["aws", "rekognition", action, "--region", "us-east-1", "--output", "json",
                             "--image-bytes", f"fileb://{chemin}"] + (["--min-confidence", "50"] if action == "detect-labels" else []),
                            check=True, capture_output=True, text=True, encoding="utf-8").stdout
    return json.loads(sortie)


def choisir_rayon(etiquettes, config, seuil):
    for etiquette in etiquettes:
        if etiquette["Confidence"] < seuil:
            continue
        for rayon in config["rayons"]:
            if etiquette["Name"] in rayon["etiquettes"]:
                return rayon["id"], etiquette
    return "", None


def main():
    with open(ATTENDUS, encoding="utf-8") as f:
        attendus = list(csv.DictReader(f))
    with open(RAYONS, encoding="utf-8") as f:
        config = json.load(f)

    if "--hors-ligne" in sys.argv:
        with open(GARDEES, encoding="utf-8") as f:
            gardees = json.load(f)
    else:
        gardees = {}
        for ligne in attendus:
            chemin = os.path.join(PHOTOS, ligne["fichier"])
            gardees[ligne["fichier"]] = {
                "etiquettes": [{"Name": e["Name"], "Confidence": round(e["Confidence"], 1)}
                               for e in rekognition("detect-labels", chemin)["Labels"]],
                "moderation": [m["Name"] for m in rekognition("detect-moderation-labels", chemin)["ModerationLabels"]],
            }
        with open(GARDEES, "w", encoding="utf-8") as f:
            json.dump(gardees, f, ensure_ascii=False, indent=1)

    justes = {s: 0 for s in SEUILS}
    produits = [l for l in attendus if l["rayon"]]
    print("| Photo | Attendu | 6 premières étiquettes (score) | " + " | ".join(f"Seuil {s}" for s in SEUILS) + " |")
    print("|---|---|---|" + "---|" * len(SEUILS))
    for ligne in attendus:
        donnees = gardees[ligne["fichier"]]
        premieres = ", ".join(f"{e['Name']} {e['Confidence']:.0f}" for e in donnees["etiquettes"][:6])
        cases = []
        for seuil in SEUILS:
            rayon, etiquette = choisir_rayon(donnees["etiquettes"], config, seuil)
            signale = not rayon or bool(donnees["moderation"])
            bon = (rayon == ligne["rayon"]) if ligne["rayon"] else signale
            if ligne["rayon"] and bon:
                justes[seuil] += 1
            texte = "signalé" if signale and not rayon else f"{rayon} ({etiquette['Name']})"
            cases.append(f"{'✅' if bon else '❌'} {texte}")
        print(f"| {ligne['fichier']} | {ligne['rayon'] or 'aucun : signalé'} | {premieres} | " + " | ".join(cases) + " |")
    print()
    for seuil in SEUILS:
        print(f"- Seuil {seuil} : {justes[seuil]}/{len(produits)} photos dans le bon rayon.")


if __name__ == "__main__":
    main()
