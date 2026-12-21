"""Mode secours de l'assistant : une recherche simple dans le catalogue, sans IA.

Utilisé seulement quand Bedrock ne répond pas (quota épuisé). Comme le modèle, il ne cite que des
produits publiés de la table et ne peut rien modifier. Il comprend :
- les mots du produit, du rayon et de la description : « bissap », « tissus », « épices » ;
- un prix maximal : « à moins de 1 500 F », « pas plus de 2000 francs », « maximum 1000 ».

    >>> chercher("Avez-vous du bissap à moins de 1 500 F ?", catalogue)
    [<fiches du bissap à 1 500 F au plus>]
"""

import re
import unicodedata

RAYONS = {
    "fruits-legumes": "fruits legumes fruit legume",
    "epices": "epices epice",
    "tissus": "tissus tissu pagne pagnes",
    "artisanat": "artisanat artisanal",
    "cosmetiques": "cosmetiques cosmetique beaute",
}

MOTS_VIDES = set("""
a ai as au aux avec avez avoir bonjour c ca ce ces cherche combien comme dans de des du elle en est et
f fcfa cfa franc francs il ils je j l la le les leur ma mais me mes moi moins mon ne ni nous on ou par
pas plus pour prix quel quelle quelles quels qu que qui quoi sa se ses si sont sur svp ta te tes toi ton
tu un une vos votre vous y voudrais veux acheter vendez avez-vous auriez merci s il plait maximum max
jusqu sous inferieur cher chere bon marche
""".split())

PRIX_MAX = re.compile(
    r"(?:moins de|moins que|pas plus de|max(?:imum)?|jusqu'?a|sous|inferieur a|en dessous de)"
    r"\s*(\d[\d .]*)")


def sans_accents(texte):
    texte = unicodedata.normalize("NFD", texte.lower().replace("\u2019", "'"))
    return "".join(c for c in texte if unicodedata.category(c) != "Mn")


def _racine(mot):
    """« mangues » et « mangue », « tissus » et « tissu » se rejoignent."""
    return mot[:-1] if len(mot) > 3 and mot[-1] in "sx" else mot


def _mots(texte):
    return {_racine(m) for m in re.findall(r"[a-z]{3,}", sans_accents(texte)) if m not in MOTS_VIDES}


STRICT = ("moins", "sous", "inferieur", "en dessous")   # « moins de 1 000 F » exclut 1 000 F


def prix_maximal(question):
    """Le prix le plus haut accepté : « moins de 1 000 » donne 999, « jusqu'à 1 000 » donne 1 000."""
    trouve = PRIX_MAX.search(sans_accents(question))
    if not trouve:
        return None
    chiffres = re.sub(r"\D", "", trouve.group(1))
    if not chiffres:
        return None
    return int(chiffres) - 1 if trouve.group(0).startswith(STRICT) else int(chiffres)


def chercher(question, produits):
    """Renvoie les produits qui contiennent un mot de la question et respectent le prix maximal."""
    mots = _mots(question)
    plafond = prix_maximal(question)
    trouves = []
    for produit in produits:
        texte = " ".join(str(produit.get(c, "")) for c in ("produit", "description", "unite"))
        texte += " " + RAYONS.get(produit.get("rayon", ""), "")
        if mots and not mots & _mots(texte):
            continue
        prix = produit.get("prix")
        if plafond is not None and (prix is None or prix > plafond):
            continue
        if mots or plafond is not None:
            trouves.append(produit)
    return trouves


def repondre(question, produits):
    """Phrase de réponse et liste des produits trouvés (au plus 6)."""
    trouves = sorted(chercher(question, produits), key=lambda p: p.get("prix") or 0)[:6]
    if not trouves:
        return "Aucun produit du catalogue ne correspond à votre demande pour le moment.", []
    noms = ", ".join(f"{p.get('produit', 'produit')} à {int(p['prix']):,} F".replace(",", " ")
                     for p in trouves[:3] if p.get("prix") is not None)
    debut = "Voici ce que j'ai trouvé dans le catalogue" if len(trouves) > 1 else "J'ai trouvé"
    return f"{debut} : {noms}." if noms else f"{debut} {len(trouves)} produit(s).", trouves
