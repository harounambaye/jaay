# Jaay

*Jaay* veut dire « vendre » en wolof. C'est la vitrine en ligne d'une coopérative fictive de vendeuses du marché Tilène : une vendeuse envoie une photo et un message vocal, Jaay reconnaît le produit, lit le prix, rédige une description, et ne publie rien sans son accord.

Projet du programme Data & IA, Orange Digital Center, décembre 2026. Données fictives uniquement.

> Ce README sera complété à la fin du projet (tâche HA10) pour permettre de tout refaire sans aide.

## Architecture

| Palier | Services |
|---|---|
| 1 | IAM, AWS Budgets |
| 2 | EC2 (vitrine de comparaison, supprimée au palier 3) |
| 3 | S3, CloudFront |
| 4 | Lambda, DynamoDB |
| 5 | Rekognition |
| 6 | Transcribe |
| 7 | Bedrock (Nova Lite, API Converse, garde-fou) |

Les règles communes de l'équipe sont dans [CONTRAT.md](CONTRAT.md).

## Prérequis

- AWS CLI 2.32.0 ou plus, connectée avec `aws login` dans la région `us-east-1`. Aucune clé d'accès.
- Git et Git Bash.
- Python 3.13.

## Premier clonage

```
git clone <adresse-du-depot>
cd jaay
git config core.hooksPath .githooks
```

## Déployer un lot

```
bash scripts/deployer.sh 40-catalogue
```

Le script crée au besoin le compartiment `jaay-artefacts-<compte>`, empaquette le modèle `infra/<lot>.yaml` et le déploie dans la pile `jaay-<lot>`, avec l'étiquette `Projet=jaay`.

## Arborescence

```
iam/        politiques IAM utilisées
infra/      modèles CloudFormation, un par lot
lambdas/    code des fonctions, un dossier par fonction
vitrine/    pages web (vitrine, page vendeuse)
donnees/    jeux de test (photos, vocaux, questions, vocabulaire)
scripts/    déploiement, semis, nettoyage
docs/       preuves de chaque palier, mesures, coûts
```
