# Palier 4 : Lambda et DynamoDB

## Ce qui a été construit (côté Fatou)

### FA4 · Vitrine reliée au catalogue
- La vitrine ne contient plus de produits écrits à la main : elle appelle la fonction `jaay-catalogue` de Harouna.
- L'adresse de la fonction est dans `vitrine/config.js`. Ce fichier ne contient aucun secret.
- La page prévoit trois cas : chargement, catalogue vide et erreur.
- Les photos sont chargées à la demande, et `wax.jpg` est passée de 645 Ko à 137 Ko.
- Un filtre par rayon permet de ne voir qu'une catégorie.
- Le texte venant du catalogue est affiché avec `textContent` : il n'est jamais interprété comme du HTML.

### FA5 · Page de dépôt de la vendeuse (`vitrine/vendeuse/index.html`)
- Deux grands boutons, pensés pour le téléphone : « Photo » ouvre l'appareil photo, « Enregistrer » démarre et arrête le vocal.
- La photo est réduite à 1 280 pixels au plus et convertie en JPEG avant l'envoi, car Rekognition n'accepte que JPEG et PNG.
- Le vocal peut être réécouté avant l'envoi, et réenregistré si besoin.
- Le format du vocal est détecté (webm sur Android, mp4 sur iPhone) et transmis à la fonction de dépôt.
- La page demande deux autorisations de dépôt à `jaay-depot` (fonction de Harouna), avec le code vendeuse dans l'en-tête `x-code-vendeuse`.
- La photo et le vocal sont envoyés directement dans S3, sous `entrees/`, avec le même identifiant de produit.
- Le code vendeuse n'est écrit ni dans la page ni dans Git : la vendeuse le tape, et la fonction le compare à celui rangé dans SSM.

## Preuves
- FA4 : un produit ajouté directement dans la table `jaay-produits` est apparu sur la vitrine CloudFront, sans aucun redéploiement.
- FA4 : le catalogue autorise uniquement l'adresse de la vitrine (en-tête CORS vérifié).
- FA5 : test sur ordinateur réussi le 20 décembre. Message « Envoyé ! » affiché, et les deux fichiers sont arrivés dans S3 avec le même identifiant : `entrees/photos/fatou/ecc4d94259de.jpg` (36 Ko) et `entrees/vocaux/fatou/ecc4d94259de.webm` (80 Ko).
- FA5 : test sur téléphone fait par Harouna lors de la relecture (je n'ai pas de téléphone à disposition).

## Ce qui a posé problème
- Le produit de test avait des accents mal encodés (« sÃ©chÃ© »). Le défaut venait de l'enregistrement dans la table, pas de la vitrine.
- Sur téléphone, la caméra et le micro ne sont autorisés qu'en HTTPS : la page doit être ouverte par l'adresse CloudFront, pas en local ni en `http://`.

## Limites
- Le code vendeuse est à retaper à chaque visite : il n'est pas mémorisé sur le téléphone.
- Un seul code est partagé par toutes les vendeuses ; la vendeuse se reconnaît à son prénom.
## Catalogue de départ (PA3)

`bash scripts/semer.sh` charge les 10 produits fictifs de `donnees/produits-demo.json` dans la table, avec leurs photos copiées dans `photos/`. Il y a 2 produits par rayon, avec des vendeuses fictives.
- **Relancer le script ne crée aucun doublon.** Chaque produit a un identifiant fixe (`demo-01` à `demo-10`), et `put-item` remplace la fiche existante. Mesuré le 21/12 : 0 fiche `demo-` avant le premier passage, 10 après, et toujours 10 après le second.
- **Les fiches passent par un fichier lu en UTF-8**, et non par la ligne de commande : c'est ce qui avait abîmé les accents plus haut (« sÃ©chÃ© »).
- `bash scripts/semer.sh --retirer` enlève les 10 produits de démonstration et leurs photos, sans toucher aux autres fiches.

## Ajouter un produit en direct, pour la preuve

À lancer dans Git Bash, depuis la racine du dépôt. Le produit apparaît sur la vitrine au prochain rafraîchissement, sans aucun redéploiement :

```bash
mkdir -p .build
cat > .build/direct.json <<'FIN'
{"id":{"S":"direct-01"},"statut":{"S":"publie"},"produit":{"S":"Tomates fraîches"},"prix":{"N":"600"},"unite":{"S":"kilo"},"rayon":{"S":"fruits-legumes"},"vendeuse":{"S":"coumba"},"description":{"S":"Tomates du jour, bien mûres."}}
FIN
AWS_CLI_FILE_ENCODING=UTF-8 aws dynamodb put-item --table-name jaay-produits --region us-east-1 --item file://.build/direct.json
```

Pour l'enlever après la preuve :

```bash
aws dynamodb delete-item --table-name jaay-produits --region us-east-1 --key '{"id":{"S":"direct-01"}}'
```

Testé le 21/12 : « Tomates fraîches » est apparu dans la réponse du catalogue dès l'ajout, et a disparu après la suppression.