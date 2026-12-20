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