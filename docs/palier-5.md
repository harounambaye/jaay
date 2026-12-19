# Palier 5 : Rekognition

## Ce qui a été construit
- Une fonction Lambda `jaay-vision`, déclenchée par une règle EventBridge à chaque photo déposée dans `entrees/photos/`.
- Elle appelle Rekognition deux fois : détection d'étiquettes et modération.
- Elle choisit le rayon grâce à `rayons.json` (liste d'étiquettes par rayon) et au seuil de confiance (70).
- Elle crée ou complète le produit avec `UpdateItem`, sans jamais écraser le travail du vocal. Le statut `brouillon` est posé avec `if_not_exists`.
- Elle passe le produit en `signale` si aucun rayon ne ressort ou si la modération alerte.
- Le rôle IAM est limité : lecture de `entrees/photos/*`, les deux appels Rekognition, `UpdateItem` sur la table, et ses journaux.

## Preuves
- Photo de mangues : rayon `fruits-legumes`, statut `brouillon`, confiance 100.
- Photo d'un mur uni : aucun rayon, statut `signale`.
- Les deux produits restent invisibles sur la vitrine, car seul le statut `publie` s'affiche.

## Ce qui a posé problème
- Le premier test a échoué avec « format d'image invalide » : la photo avait été abîmée par la redirection `>` de PowerShell. La fonction marchait ; le fichier était faux.
- La page de dépôt convertit la photo en JPEG avant l'envoi, car Rekognition n'accepte que JPEG et PNG.

## Limites
- Mesure sur dix photos et seuil : à faire avec Papa (PA5).
- Un bissap ou un wax est-il reconnu comme tel, ou seulement comme une boisson ou un tissu ? À tester avec ses photos.