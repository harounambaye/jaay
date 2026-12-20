# Palier 6 — La voix devient une fiche (HA7)

## Le chemin

```
vocal déposé (entrees/vocaux/<vendeuse>/<id>.<ext>)
  └─ EventBridge « jaay-vocal-depose » ─> jaay-transcription
        └─ Transcribe fr-FR (vocabulaire jaay-marche s'il existe) ─> transcriptions/<id>.json
              └─ EventBridge « jaay-transcription-finie » ─> jaay-extraction
                    └─ UpdateItem sur le brouillon <id> : transcription, produit, prix, unite
```

La photo et le vocal portent le même identifiant : le rayon (jaay-vision) et le texte
(jaay-extraction) arrivent sur la même fiche, dans n'importe quel ordre, sans s'écraser.

## Les règles d'extraction

Fichier `lambdas/extraction/regles.py`, sans appel payant.

- **Prix** : un nombre suivi d'un mot de monnaie (francs, F, FCFA, CFA), en chiffres
  (« 1 000 F », « 1500F ») ou en lettres (« deux mille cinq cents », « quatre-vingt-dix »).
- **Unité** : kilo, sachet, litre, mètre, pièce, tas.
- **Nom** : ce qui précède le premier nombre, sans « bonjour, j'ai du… ».
- **En cas de doute, le champ reste vide** et la vendeuse le complète sur la page de validation :
  deux prix différents, un nombre sans monnaie, un prix hors de 25 à 1 000 000 F, du wolof.

Tests : `python -m unittest tests.test_extraction tests.test_voix -v` (18 tests, dont les 10 phrases types).

## Essai de bout en bout (20/12)

Vocal fabriqué avec Amazon Polly (voix Léa, fr-FR) : « Mangues de Casamance, mille francs le kilo. »
Déposé avec une photo de mangues par jaay-depot, comme une vendeuse.

| Étape | Résultat |
|---|---|
| Dépôt (photo et vocal) | 200, puis 204 et 204 |
| Rayon (jaay-vision) | fruits-legumes, confiance 100 |
| Transcription (sans vocabulaire) | « Manque de casamance, 1000 francs le kilo. » en 9 s |
| Extraction | produit « Manque de casamance », prix 1000, unité kilo |
| Statut | brouillon (rien n'est publié sans la vendeuse) |

À retenir pour PA6 : sans vocabulaire, Transcribe entend **« Manque »** au lieu de « Mangues ».
C'est exactement le cas que le vocabulaire `jaay-marche` doit corriger ; la mesure
« avec ou sans vocabulaire » de Papa pourra repartir de cette phrase.

Données de test effacées après l'essai (fiche, photo, vocal, transcription, tâche Transcribe).
