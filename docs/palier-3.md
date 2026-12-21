# Palier 3 : S3 et CloudFront

## Ce qui a été construit
- Deux compartiments S3 privés et chiffrés : un pour le site, un pour les photos.
- Gestion des versions activée sur le compartiment des photos.
- Une distribution CloudFront avec contrôle d'accès à l'origine (OAC) : seul CloudFront peut lire les compartiments.
- Redirection automatique vers HTTPS, objet racine `index.html`.
- `/photos/*` est servi depuis le compartiment des photos, et seul le préfixe `photos/` est lisible (jamais `entrees/`).
- Notifications EventBridge activées sur le compartiment des photos, pour les paliers 5 et 6.
- Paiement à l'usage, sans forfait CloudFront, pour que le nettoyage reste possible.

## Preuves
- La vitrine s'ouvre en HTTPS sur l'adresse `cloudfront.net` (capture jointe).
- L'URL directe du compartiment du site renvoie 403 : l'accès public est bloqué.
- Instance EC2 : à résilier après la preuve du palier 2.

## Ce qui a posé problème
AWS a d'abord refusé la création de CloudFront : le compte devait être vérifié. Un dossier d'assistance a été ouvert et le compte a été vérifié le lendemain.

## Comparaison des coûts
Sur EC2, la vitrine coûtait environ 10,42 $ par mois, tout notre budget, même sans visiteur : instance t4g.micro 6,13 $, adresse IPv4 publique 3,65 $, disque de 8 Go 0,64 $. Sur S3 et CloudFront, elle coûte moins d'un centime par mois, car CloudFront offre 1 To et 10 millions de requêtes par mois. Le détail et la dépense réelle du compte sont dans `docs/couts.md` (PA2).