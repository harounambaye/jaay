# Observabilité : les coulisses de Jaay

## Ce qui a été ajouté

- **Tableau de bord CloudWatch `jaay`** (console AWS) : appels, erreurs et durée moyenne des 8 fonctions Lambda, dans l'ordre du fil rouge.
- **Onglet « Coulisses » dans l'application** (`#/coulisses`) : la même activité, lisible par tous, actualisée toutes les 30 secondes. Une ligne qui reçoit de nouveaux appels clignote et Awa dit ce qui bouge.
- **Fonction `jaay-coulisses`** : elle lit les métriques dans CloudWatch et les renvoie à la page.

Lot CloudFormation : `infra/80-observabilite.yaml`, déployé par

```bash
bash scripts/deployer.sh 80-observabilite Origine=https://<adresse>.cloudfront.net
```

## Pourquoi c'est gratuit

| Élément | Prix | Ce que Jaay en fait |
|---|---|---|
| Métriques Lambda (appels, erreurs, durée) | envoyées d'office, gratuites | aucune métrique personnalisée |
| Tableau de bord | 3 gratuits, 50 métriques chacun | 1 tableau, 24 métriques |
| `GetMetricStatistics` | dans le million de requêtes API gratuites par mois | 24 requêtes par lecture, réponse gardée 60 s en mémoire |
| `GetMetricData` | payant | **non utilisé** |

Au pire, une page ouverte en continu fait 24 requêtes par minute, soit environ 1 million par mois : la limite gratuite.

## Droits

Le rôle `jaay-coulisses` n'a qu'une action : `cloudwatch:GetMetricStatistics`. AWS n'accepte pas de la limiter à une ressource (`"*"` obligatoire), mais elle ne fait que lire des chiffres. L'adresse de la fonction n'accepte que la méthode GET, et le CORS n'autorise que la vitrine.

## Pour la démo (2 minutes)

1. Ouvrir l'onglet **Coulisses** sur un second écran.
2. Déposer un produit depuis l'onglet **Vendre**.
3. Dans la minute qui suit, les lignes Dépôt, Photo → rayon, Vocal → texte puis Nom, prix, unité clignotent l'une après l'autre : c'est le fil rouge, vu depuis AWS.
4. Montrer les compteurs d'erreurs à zéro, puis le tableau de bord `jaay` dans la console pour les courbes détaillées.

Les métriques Lambda arrivent dans CloudWatch avec environ une minute de retard.

## Nettoyage

`scripts/nettoyer.sh` supprime la pile `jaay-80-observabilite` en premier : elle emporte le tableau de bord, la fonction et son rôle.
