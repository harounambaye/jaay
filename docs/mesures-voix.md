# Mesure des vocaux (PA6)

Mesure faite le 21 décembre 2026 dans us-east-1. Script : `python scripts/comparer_vocabulaire.py`.

## Méthode

1. Le jeu de test compte **10 vocaux français et 1 vocal en wolof**. Ils sont dans `donnees/vocaux-test/` et leurs attendus dans `donnees/attendus-voix.csv`.
2. Chaque vocal passe **deux fois** dans Amazon Transcribe en fr-FR, sans puis avec le vocabulaire `jaay-marche`.
3. Chaque transcription passe ensuite dans les règles de `jaay-extraction`, avec exactement le même code que la fonction déployée.
4. Critère de réussite du palier : **le prix et l'unité sont justes sur au moins 8 vocaux sur 10**. Le nom est mesuré à part, car la vendeuse le relit de toute façon à la validation.

**Limite à connaître.** Les vocaux sont produits par Amazon Polly, avec 5 voix différentes (Léa, Céline, Mathieu, Rémi, et Isabelle, voix belge) qui remplacent les volontaires. Une voix de synthèse articule mieux qu'une vendeuse au marché, avec du bruit autour. Les résultats sont donc un **plafond**. Pour refaire la mesure avec de vraies voix, il suffit de remplacer les fichiers mp3 par des enregistrements aux mêmes noms, puis de relancer le script.

## Résultats

| | Prix et unité justes | Nom exact |
|---|---|---|
| Sans vocabulaire | **10 / 10** | 5 / 10 |
| Avec `jaay-marche` | **10 / 10** | 6 / 10 |
| Avec `jaay-marche` et les corrections ajoutées après la mesure | **10 / 10** | 8 / 10 |

Le critère de 8 sur 10 est atteint, avec ou sans vocabulaire. Les prix en lettres (« sept cent cinquante », « deux mille cinq cents ») sont bien convertis : Transcribe les écrit en chiffres, et les règles lisent les deux formes.

### Détail, vocal par vocal (avant corrections)

| Vocal | Voix | Attendu | Mode | Transcription | Extraction | Prix et unité | Nom |
|---|---|---|---|---|---|---|---|
| v01.mp3 (fr) | Lea | Bissap séché · 1200 · sachet | sans | « Bissape séchée, 1200 francs le sachet. » | Bissap séchée · 1200 · sachet | ✅ | ❌ |
| v01.mp3 (fr) | Lea | Bissap séché · 1200 · sachet | avec | « Bisssap séchée, 1200 francs le sachet. » | Bisssap séchée · 1200 · sachet | ✅ | ❌ |
| v02.mp3 (fr) | Celine | Mangues de Casamance · 1000 · kilo | sans | « Mango de Casamance 1 000 francs le kilo. » | Mango de Casamance · 1000 · kilo | ✅ | ❌ |
| v02.mp3 (fr) | Celine | Mangues de Casamance · 1000 · kilo | avec | « mangangues de Casamance 1 000 francs le kilo. » | Mangangues de Casamance · 1000 · kilo | ✅ | ❌ |
| v03.mp3 (fr) | Mathieu | Poivre de Sélim · 500 · sachet | sans | « Poivre de Sélim, 500 francs le sachet. » | Poivre de Sélim · 500 · sachet | ✅ | ✅ |
| v03.mp3 (fr) | Mathieu | Poivre de Sélim · 500 · sachet | avec | « Poivre de Sélim, 500 francs le sachet. » | Poivre de Sélim · 500 · sachet | ✅ | ✅ |
| v04.mp3 (fr) | Remi | Beurre de karité · 2500 · pièce | sans | « Beurre de karité, 2500 francs la pièce. » | Beurre de karité · 2500 · pièce | ✅ | ✅ |
| v04.mp3 (fr) | Remi | Beurre de karité · 2500 · pièce | avec | « Beurre de karité, 2500 francs la pièce. » | Beurre de karité · 2500 · pièce | ✅ | ✅ |
| v05.mp3 (fr) | Lea | Pagne wax · 3000 · mètre | sans | « Pagax, 3 000 francs le mètre. » | Pagax · 3000 · mètre | ✅ | ❌ |
| v05.mp3 (fr) | Lea | Pagne wax · 3000 · mètre | avec | « Pagax, 3 000 francs le mètre. » | Pagax · 3000 · mètre | ✅ | ❌ |
| v06.mp3 (fr) | Celine | Huile de palme · 1500 · litre | sans | « huile de palme 1 500 francs le litre. » | Huile de palme · 1500 · litre | ✅ | ✅ |
| v06.mp3 (fr) | Celine | Huile de palme · 1500 · litre | avec | « huile de palme 1 500 francs le litre. » | Huile de palme · 1500 · litre | ✅ | ✅ |
| v07.mp3 (fr) | Mathieu | Gombo frais · 500 · tas | sans | « Gombe frais, 500 francs le tas. » | Gombe frais · 500 · tas | ✅ | ❌ |
| v07.mp3 (fr) | Mathieu | Gombo frais · 500 · tas | avec | « gombo frais, 500 francs le tas. » | Gombo frais · 500 · tas | ✅ | ✅ |
| v08.mp3 (fr) | Remi | Panier tressé · 4000 · pièce | sans | « Panier tressé, 4000 francs la pièce. » | Panier tressé · 4000 · pièce | ✅ | ✅ |
| v08.mp3 (fr) | Remi | Panier tressé · 4000 · pièce | avec | « Panier tressé, 4000 francs la pièce. » | Panier tressé · 4000 · pièce | ✅ | ✅ |
| v09.mp3 (fr) | Isabelle | Bazin riche · 6000 · mètre | sans | « Bazin riche, 6000 francs le mètre. » | Bazin riche · 6000 · mètre | ✅ | ✅ |
| v09.mp3 (fr) | Isabelle | Bazin riche · 6000 · mètre | avec | « bazin riche, 6000 francs le mètre. » | Bazin riche · 6000 · mètre | ✅ | ✅ |
| v10.mp3 (fr) | Lea | Arachides grillées · 750 · sachet | sans | « A Rachid Grillé, 750 francs le sachet. » | Rachid grillé · 750 · sachet | ✅ | ❌ |
| v10.mp3 (fr) | Lea | Arachides grillées · 750 · sachet | avec | « A Rachid Grillé, 750 francs le sachet. » | Rachid grillé · 750 · sachet | ✅ | ❌ |
| w01.mp3 (wo) | Lea | Bissap · 1000 · sachet | sans | « BAB, Jannie France Chabi. » | Bab · ? · ? | ❌ | ❌ |
| w01.mp3 (wo) | Lea | Bissap · 1000 · sachet | avec | « Bisssap B, Jannie France Chabi. » | Bisssap b · ? · ? | ❌ | ❌ |

## Ce que le vocabulaire change

- **Il aide** sur les mots que le français ne connaît pas : « Gombe » devient « gombo ».
- **Il ne règle pas tout.** « Pagne wax » reste « Pagax » et « Arachides » reste « A Rachid » : le vocabulaire guide la reconnaissance, il ne la remplace pas.
- **Il a des effets de bord.** « Bissap » devient « Bisssap » et « Mangues » devient « mangangues » : Transcribe colle la forme du vocabulaire sur un son proche.

Nous gardons le vocabulaire, qui donne un nom exact de plus, et nous corrigeons les confusions mesurées dans `lambdas/extraction/regles.py` : Bisssap, Mango, mangangues, Pagax et Gombe. Seul le premier mot du nom est corrigé, et chaque correction a son test dans `tests/test_extraction.py`. Ces corrections viennent de ce jeu de test. Elles ne prouvent donc rien sur d'autres voix : c'est la vendeuse, à la validation, qui garantit le nom final.

Restent faux après correction :
- « Bissap séchée » au lieu de « séché » : simple accord, sans conséquence ;
- « Rachid grillé » au lieu de « Arachides grillées ».

## Test en wolof

« Bissap bi, junni franc sachet bi. » (« le bissap, mille francs le sachet ») est transcrit « BAB, Jannie France Chabi. » sans vocabulaire, et « Bisssap B, Jannie France Chabi. » avec.

Transcribe ne propose pas le wolof. En fr-FR, les nombres wolof (« junni » = mille) ne sont pas compris, donc **aucun prix** n'est extrait, et le champ reste vide comme prévu. La vendeuse le complète à la validation.

C'est une limite à dire au jury : Jaay attend un vocal en français, et le mélange français-wolof courant au marché n'est compris que pour les noms de produits du vocabulaire. Ce test est lu par une voix française. Il faut le refaire avec un vrai locuteur wolof.

## Coût

22 tâches Transcribe, facturées au moins 15 secondes chacune à 0,024 $ la minute : **environ 0,13 $**. Les tâches et les copies dans S3 sont supprimées par le script.