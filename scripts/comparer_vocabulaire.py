"""Mesure des vocaux (PA6) : chaque vocal de test passe deux fois dans Amazon Transcribe, avec et sans
le vocabulaire jaay-marche, puis dans les règles d'extraction de jaay-extraction. Le résultat est
comparé à donnees/attendus-voix.csv et imprimé en tableau Markdown, prêt pour docs/mesures-voix.md.

Usage (depuis la racine du dépôt, après aws login) :
    python scripts/comparer_vocabulaire.py

Un vocal absent de donnees/vocaux-test/ est synthétisé avec Amazon Polly, avec la voix indiquée dans
le fichier des attendus. Pour tester de vraies voix, il suffit de remplacer le fichier par un
enregistrement au même nom.
Coût : Transcribe facture au moins 15 s par tâche, soit environ 0,006 $ par tâche et 0,13 $ pour
les 22 tâches. Les tâches et les copies dans S3 sont supprimées à la fin.
"""
import csv
import json
import os
import ssl
import subprocess
import sys
import time
import unicodedata
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "lambdas", "extraction"))
from regles import extraire  # noqa: E402  (les mêmes règles que la fonction déployée)

REGION = "us-east-1"
VOCABULAIRE = "jaay-marche"
DOSSIER = os.path.join(RACINE, "donnees", "vocaux-test")
ATTENDUS = os.path.join(RACINE, "donnees", "attendus-voix.csv")
NEURONALES = {"Remi", "Isabelle"}          # ces voix Polly n'existent qu'en moteur neuronal


def aws(*arguments):
    sortie = subprocess.run(["aws", *arguments, "--region", REGION, "--output", "json"],
                            check=True, capture_output=True, text=True, encoding="utf-8").stdout
    return json.loads(sortie) if sortie.strip() else {}


def simplifier(texte):
    texte = unicodedata.normalize("NFD", str(texte or "")).encode("ascii", "ignore").decode()
    return " ".join(texte.lower().split())


def lire_transcription(adresse):
    contexte = ssl.create_default_context()
    if os.environ.get("AWS_CA_BUNDLE"):
        contexte.load_verify_locations(os.environ["AWS_CA_BUNDLE"])
    with urllib.request.urlopen(adresse, context=contexte) as reponse:
        return json.load(reponse)["results"]["transcripts"][0]["transcript"]


def main():
    with open(ATTENDUS, encoding="utf-8") as f:
        attendus = list(csv.DictReader(f))
    os.makedirs(DOSSIER, exist_ok=True)

    # 1. Les vocaux manquants sont synthétisés
    for ligne in attendus:
        chemin = os.path.join(DOSSIER, ligne["fichier"])
        if not os.path.exists(chemin):
            moteur = "neural" if ligne["voix"] in NEURONALES else "standard"
            subprocess.run(["aws", "polly", "synthesize-speech", "--region", REGION, "--engine", moteur,
                            "--voice-id", ligne["voix"], "--output-format", "mp3", "--text", ligne["phrase"], chemin],
                           check=True, capture_output=True)
            print(f"synthétisé : {ligne['fichier']} ({ligne['voix']})", file=sys.stderr)

    # 2. Copie dans le compartiment des artefacts, puis deux tâches par vocal
    compte = aws("sts", "get-caller-identity")["Account"]
    compartiment = f"jaay-artefacts-{compte}"
    horodatage = int(time.time())
    taches = []
    for ligne in attendus:
        cle = f"mesures/voix/{ligne['fichier']}"
        subprocess.run(["aws", "s3", "cp", os.path.join(DOSSIER, ligne["fichier"]), f"s3://{compartiment}/{cle}",
                        "--region", REGION, "--only-show-errors"], check=True)
        for mode in ("sans", "avec"):
            nom = f"jaay-mesure-{ligne['fichier'].split('.')[0]}-{mode}-{horodatage}"
            arguments = ["transcribe", "start-transcription-job", "--transcription-job-name", nom,
                         "--language-code", "fr-FR", "--media-format", "mp3",
                         "--media", f"MediaFileUri=s3://{compartiment}/{cle}"]
            if mode == "avec":
                arguments += ["--settings", f"VocabularyName={VOCABULAIRE}"]
            aws(*arguments)
            taches.append((ligne, mode, nom))
    print(f"{len(taches)} tâches lancées, attente des résultats…", file=sys.stderr)

    # 3. Attente, lecture et extraction
    resultats = {}
    for ligne, mode, nom in taches:
        while True:
            tache = aws("transcribe", "get-transcription-job", "--transcription-job-name", nom)["TranscriptionJob"]
            if tache["TranscriptionJobStatus"] in ("COMPLETED", "FAILED"):
                break
            time.sleep(4)
        texte = lire_transcription(tache["Transcript"]["TranscriptFileUri"]) if tache["TranscriptionJobStatus"] == "COMPLETED" else ""
        fiche = extraire(texte) if texte else {"produit": None, "prix": None, "unite": None}
        resultats[(ligne["fichier"], mode)] = (texte, fiche)
        aws("transcribe", "delete-transcription-job", "--transcription-job-name", nom)
    subprocess.run(["aws", "s3", "rm", f"s3://{compartiment}/mesures/voix/", "--recursive", "--region", REGION,
                    "--only-show-errors"], check=True)

    # 4. Tableau
    bilan = {"sans": [0, 0, 0], "avec": [0, 0, 0]}       # prix+unité justes, nom juste, total (français seul)
    print("| Vocal | Voix | Attendu | Mode | Transcription | Extraction | Prix et unité | Nom |")
    print("|---|---|---|---|---|---|---|---|")
    for ligne in attendus:
        for mode in ("sans", "avec"):
            texte, fiche = resultats[(ligne["fichier"], mode)]
            prix_juste = fiche["prix"] == int(ligne["prix"]) and fiche["unite"] == ligne["unite"]
            nom_juste = simplifier(fiche["produit"]) == simplifier(ligne["produit"])
            if ligne["langue"] == "fr":
                bilan[mode][0] += prix_juste
                bilan[mode][1] += nom_juste
                bilan[mode][2] += 1
            extrait = f"{fiche['produit'] or '?'} · {fiche['prix'] or '?'} · {fiche['unite'] or '?'}"
            attendu = f"{ligne['produit']} · {ligne['prix']} · {ligne['unite']}"
            print(f"| {ligne['fichier']} ({ligne['langue']}) | {ligne['voix']} | {attendu} | {mode} | « {texte} » | {extrait} "
                  f"| {'✅' if prix_juste else '❌'} | {'✅' if nom_juste else '❌'} |")
    print()
    for mode, (prix, noms, total) in bilan.items():
        print(f"- **{mode} vocabulaire** : prix et unité justes sur {prix}/{total} vocaux français, nom exact sur {noms}/{total}.")


if __name__ == "__main__":
    main()
