"""Extraction du nom, du prix et de l'unité à partir d'une phrase transcrite.

Règles simples, sans appel payant. Principe : en cas de doute, on laisse le champ vide,
et la vendeuse le complète sur la page de validation.

    >>> extraire("Mangues de Casamance, mille francs le kilo.")
    {'produit': 'Mangues de Casamance', 'prix': 1000, 'unite': 'kilo'}
"""

import re

NOMBRES = {
    "zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
    "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12,
    "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20,
    "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
}
MULTIPLICATEURS = {"cent": 100, "cents": 100, "mille": 1000, "milles": 1000,
                   "million": 1_000_000, "millions": 1_000_000}

UNITES = {
    "kilo": "kilo", "kilos": "kilo", "kg": "kilo", "kilogramme": "kilo", "kilogrammes": "kilo",
    "sachet": "sachet", "sachets": "sachet",
    "litre": "litre", "litres": "litre",
    "mètre": "mètre", "mètres": "mètre", "metre": "mètre", "metres": "mètre",
    "pièce": "pièce", "pièces": "pièce", "piece": "pièce", "pieces": "pièce",
    "unité": "pièce", "unités": "pièce",
    "tas": "tas",
}
MONNAIE = {"franc", "francs", "f", "fcfa", "cfa"}

# Mots de politesse ou d'introduction, retirés au début du nom du produit.
DEBUTS_INUTILES = {
    "bonjour", "salut", "alors", "voici", "voilà", "voila", "aujourd'hui", "aujourdhui",
    "j'ai", "jai", "je", "vends", "vend", "nous", "avons", "on", "a", "il", "y", "ici",
    "du", "de", "des", "la", "le", "les", "l'", "d'", "un", "une",
}
# Mots retirés à la fin du nom, juste avant le prix.
FINS_INUTILES = {"à", "a", "au", "aux", "pour", "c'est", "cest", "est", "le", "la", "les",
                 "prix", "de", "du", "des", "et", "fait", "font", "coûte", "coute", "coûtent"}

# Confusions fréquentes de Transcribe sur les produits du marché (mesurées : « Mangues » devient
# « Manque », même avec le vocabulaire jaay-marche, car « manque » est un mot français courant).
# Les suivantes viennent de la mesure PA6 (docs/mesures-voix.md). Seul le premier mot du nom est
# corrigé : « Bissap qui ne manque jamais » reste intact. La vendeuse relit tout à la validation.
CORRECTIONS = {"manque": "mangue", "manques": "mangues", "mango": "mangue", "mangangues": "mangues",
               "bissape": "bissap", "bisssap": "bissap", "wacs": "wax", "pagax": "pagne wax",
               "gombe": "gombo"}
# Noms propres qui gardent leur majuscule dans le nom du produit.
NOMS_PROPRES = {"casamance": "Casamance", "tilène": "Tilène", "sandaga": "Sandaga", "médina": "Médina",
                "colobane": "Colobane", "dakar": "Dakar", "thiès": "Thiès", "sélim": "Sélim"}

PRIX_MIN, PRIX_MAX = 25, 1_000_000
CHIFFRES = re.compile(r"^\d+$")


def _mots(texte):
    """Découpe en mots minuscules : '1 000' devient '1000', 'quatre-vingt' devient 'quatre vingt'."""
    texte = texte.lower().replace("\u2019", "'")
    texte = re.sub(r"(?<=\d)[ .\u00a0\u202f](?=\d{3}\b)", "", texte)   # 1 000 / 1.000 -> 1000
    texte = re.sub(r"(\d)(f|fcfa)\b", r"\1 \2", texte)                  # 1500f -> 1500 f
    texte = re.sub(r"(?<=[a-zàâçéèêëîïôûù])-(?=[a-zàâçéèêëîïôûù])", " ", texte)
    return re.findall(r"[a-zàâçéèêëîïôûùœ']+|\d+", texte)


def _valeur_de(mots):
    """Convertit une suite de mots-nombres français en entier : 'deux mille cinq cents' -> 2500."""
    total, courant = 0, 0
    for mot in mots:
        if mot == "et":
            continue
        if mot in NOMBRES:
            valeur = NOMBRES[mot]
            if valeur == 20 and courant % 100 == 4:      # quatre-vingt
                courant += 76
            else:
                courant += valeur
        elif mot in ("cent", "cents"):
            courant = max(courant, 1) * 100
        elif mot in ("mille", "milles"):
            total += max(courant, 1) * 1000
            courant = 0
        elif mot in ("million", "millions"):
            total += max(courant, 1) * 1_000_000
            courant = 0
    return total + courant


def _nombres(mots):
    """Repère les nombres (en chiffres ou en lettres) : liste de (début, fin, valeur)."""
    trouves, i = [], 0
    while i < len(mots):
        if CHIFFRES.match(mots[i]):
            trouves.append((i, i + 1, int(mots[i])))
            i += 1
            continue
        if mots[i] in NOMBRES or mots[i] in MULTIPLICATEURS:
            j = i
            while j < len(mots) and (mots[j] in NOMBRES or mots[j] in MULTIPLICATEURS
                                     or (mots[j] == "et" and j + 1 < len(mots) and mots[j + 1] in NOMBRES)):
                j += 1
            seul = j - i == 1 and mots[i] in ("un", "une")   # « un kilo » : un article, pas un prix
            if not seul:
                trouves.append((i, j, _valeur_de(mots[i:j])))
            i = j
            continue
        i += 1
    return trouves


def _est_monnaie(mots, position):
    return position < len(mots) and mots[position] in MONNAIE


def _unite(mots, depuis):
    """Cherche l'unité juste après le prix, sinon n'importe où dans la phrase."""
    for mot in mots[depuis:depuis + 4]:
        if mot in UNITES:
            return UNITES[mot]
    for mot in mots:
        if mot in UNITES:
            return UNITES[mot]
    return None


def _produit(mots):
    while mots and mots[0] in DEBUTS_INUTILES:
        mots = mots[1:]
    while mots and mots[-1] in FINS_INUTILES:
        mots = mots[:-1]
    if not mots:
        return None
    mots = [CORRECTIONS.get(mots[0], mots[0])] + mots[1:6]           # seul le premier mot est corrigé
    mots = [NOMS_PROPRES.get(m, m) for m in mots]
    nom = " ".join(mots)
    return nom[0].upper() + nom[1:]


def extraire(texte):
    """Renvoie {'produit', 'prix', 'unite'} ; chaque valeur vaut None en cas de doute."""
    mots = _mots(texte or "")
    nombres = _nombres(mots)

    # Un prix est un nombre suivi d'un mot de monnaie : « mille francs », « 1500 F ».
    prix_trouves = [(debut, fin, valeur) for debut, fin, valeur in nombres if _est_monnaie(mots, fin)]
    valeurs = {valeur for _, _, valeur in prix_trouves}

    prix, fin_prix = None, 0
    if len(valeurs) == 1:                            # plusieurs prix différents : doute
        valeur = valeurs.pop()
        if PRIX_MIN <= valeur <= PRIX_MAX:
            prix = valeur
        fin_prix = prix_trouves[0][1] + 1            # après le mot de monnaie
        if fin_prix < len(mots) and mots[fin_prix] == "cfa":
            fin_prix += 1

    # Le nom est ce qui précède le premier nombre ; sans nombre, le début de la phrase.
    limite = nombres[0][0] if nombres else len(mots)
    premiere_virgule = (texte or "").split(",")[0]
    if not nombres and premiere_virgule != texte:
        limite = len(_mots(premiere_virgule))
    produit = _produit(mots[:limite])

    return {"produit": produit, "prix": prix, "unite": _unite(mots, fin_prix)}
