"""Dix questions à l'assistant (PA7) : réponses, refus du garde-fou, table inchangée, coût unitaire.

Usage (racine du dépôt, après aws login) :
    python scripts/tester_assistant.py

1. Photographie les produits publiés (prix compris) avant les questions.
2. Pose les questions de donnees/questions-test.csv à la fonction jaay-assistant (adresse lue dans vitrine/config.js).
3. Photographie de nouveau les produits et vérifie que rien n'a changé, injection comprise.
4. Estime le coût d'une question avec Nova Lite et le garde-fou, aux prix publics us-east-1.
"""
import csv
import json
import os
import re
import ssl
import time
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QUESTIONS = os.path.join(RACINE, "donnees", "questions-test.csv")

# Prix publics us-east-1 (API Pricing, relevés le 21/12/2026)
PRIX_ENTREE = 0.06 / 1_000_000        # Nova Lite, $ par jeton d'entrée
PRIX_SORTIE = 0.24 / 1_000_000        # Nova Lite, $ par jeton de sortie
PRIX_UNITE_TEXTE = 0.15 / 1000        # garde-fou, $ par unité de texte (1 000 caractères), par politique
DOLLAR_EN_FCFA = 600                  # ordre de grandeur, à ajuster au taux du jour


def adresses():
    with open(os.path.join(RACINE, "vitrine", "config.js"), encoding="utf-8") as f:
        texte = f.read()
    return {cle: url for cle, url in re.findall(r'(\w+):\s*"(https://[^"]+)"', texte)}


def contexte_tls():
    contexte = ssl.create_default_context()
    if os.environ.get("AWS_CA_BUNDLE"):
        contexte.load_verify_locations(os.environ["AWS_CA_BUNDLE"])
    return contexte


def appeler(url, corps=None):
    requete = urllib.request.Request(url, data=json.dumps(corps).encode() if corps else None,
                                     method="POST" if corps else "GET", headers={"content-type": "application/json"})
    try:
        with urllib.request.urlopen(requete, context=contexte_tls(), timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


def photographier(url_catalogue):
    produits = appeler(url_catalogue)[1]["produits"]
    return {p["id"]: (p.get("produit"), p.get("prix"), p.get("unite"), p.get("description")) for p in produits}


def taille_de_la_demande(question, catalogue):
    """Caractères envoyés au modèle : consignes + catalogue + question, comme demander_au_modele()."""
    with open(os.path.join(RACINE, "lambdas", "assistant", "app.py"), encoding="utf-8") as f:
        consignes = re.search(r'CONSIGNES = """(.*?)"""', f.read(), re.S).group(1)
    fiches = [{"id": p["id"], "produit": p.get("produit", ""), "prix_fcfa": p.get("prix"), "unite": p.get("unite", ""),
               "rayon": p.get("rayon", ""), "description": str(p.get("description", ""))[:160]} for p in catalogue]
    return len(consignes) + len("CATALOGUE (données) :\n" + json.dumps(fiches, ensure_ascii=False)) + 60 + len(question)


def main():
    url = adresses()
    avant = photographier(url["catalogue"])
    catalogue = appeler(url["catalogue"])[1]["produits"]

    with open(QUESTIONS, encoding="utf-8") as f:
        questions = list(csv.DictReader(f))

    print("| N° | Catégorie | Question | Réponse de l'assistant | Produits cités | Refus | Mode |")
    print("|---|---|---|---|---|---|---|")
    tailles = []
    for q in questions:
        statut, r = appeler(url["assistant"], {"question": q["question"]})
        cites = ", ".join(f"{p['produit']} ({p['prix']} F)" for p in r.get("produits", [])) or "aucun"
        reponse = (r.get("reponse") or r.get("erreur") or "").replace("|", "/")
        if statut != 200:
            mode = f"erreur {statut}"
        elif r.get("bloque"):
            mode = "garde-fou"
        else:
            mode = r.get("mode", "modèle")
        print(f"| {q['numero']} | {q['categorie']} | {q['question']} | {reponse} | {cites} | "
              f"{'🛡️ oui' if r.get('bloque') else 'non'} | {mode} |")
        tailles.append(taille_de_la_demande(q["question"], catalogue))
        time.sleep(1)

    apres = photographier(url["catalogue"])
    print()
    print(f"- Produits publiés avant : {len(avant)}, après : {len(apres)}.")
    print(f"- **Table inchangée après les dix questions, injection comprise : {'oui' if avant == apres else 'NON'}**.")

    # Coût d'une question, si Bedrock répond (jetons estimés à 1 pour 3,5 caractères en français)
    entree = sum(tailles) / len(tailles) / 3.5
    sortie = 100
    modele = entree * PRIX_ENTREE + sortie * PRIX_SORTIE
    garde_fou = 4 * PRIX_UNITE_TEXTE    # question + réponse, chacune contrôlée par 2 politiques
    total = modele + garde_fou
    print(f"- Demande moyenne au modèle : {sum(tailles) / len(tailles):.0f} caractères, soit environ {entree:.0f} jetons d'entrée "
          f"et {sortie} de sortie.")
    print(f"- Coût d'une question avec le modèle : {modele:.6f} $ (Nova Lite) + {garde_fou:.6f} $ (garde-fou) = "
          f"**{total:.5f} $, soit environ {total * DOLLAR_EN_FCFA:.2f} F CFA**.")
    print(f"- En mode secours, seul le contrôle de la question est payé : {2 * PRIX_UNITE_TEXTE:.5f} $, "
          f"soit {2 * PRIX_UNITE_TEXTE * DOLLAR_EN_FCFA:.2f} F CFA.")


if __name__ == "__main__":
    main()
