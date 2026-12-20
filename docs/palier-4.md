# Palier 4 : Lambda et DynamoDB

## Ce qui a été construit (côté Fatou)
- La vitrine ne contient plus de produits écrits à la main : elle appelle la fonction `jaay-catalogue` de Harouna.
- L'adresse de la fonction est dans `vitrine/config.js`. Ce fichier ne contient aucun secret.
- La page prévoit trois cas : chargement, catalogue vide et erreur.
- Les photos sont chargées à la demande, et `wax.jpg` est passée de 645 Ko à 137 Ko.
- Un filtre par rayon permet de ne voir qu'une catégorie.
- Le texte venant du catalogue est affiché avec `textContent` : il n'est jamais interprété comme du HTML.

## Preuve
- Un produit ajouté directement dans la table `jaay-produits` est apparu sur la vitrine CloudFront, sans aucun redéploiement.
- Le catalogue autorise uniquement l'adresse de la vitrine (en-tête CORS vérifié).

## Ce qui reste à faire
- Page de dépôt de la vendeuse (FA5) : photo et vocal testés en local, envoi vers `jaay-depot` à brancher.
- Test sur Android et iPhone.

## Problème rencontré
Le produit de test avait des accents mal encodés (« sÃ©chÃ© »). Le défaut venait de l'enregistrement dans la table, pas de la vitrine.