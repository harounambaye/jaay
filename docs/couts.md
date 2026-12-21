# Coûts de Jaay (PA2, PA8)

Prix publics us-east-1, relevés le 21/12/2026 avec l'API Pricing d'AWS (`aws pricing get-products`). Le taux retenu est 1 $ ≈ 600 F CFA (ordre de grandeur, à ajuster au taux du jour).

## Paliers 2 et 3 : un serveur EC2, puis S3 et CloudFront

### Un mois complet de la vitrine sur EC2 (palier 2)

| Poste | Prix | Un mois (730 h) |
|---|---|---|
| Instance `t4g.micro` (Linux) | 0,0084 $ / h | 6,13 $ |
| Adresse IPv4 publique | 0,005 $ / h | 3,65 $ |
| Volume EBS gp3 de 8 Go (taille par défaut d'Amazon Linux 2023) | 0,08 $ / Go-mois | 0,64 $ |
| **Total** | | **10,42 $ / mois, soit environ 6 250 F CFA** |

C'est **tout le budget du projet** (alerte à 10 $), pour une page qui ne change presque jamais. C'est pourquoi l'instance disparaît au palier 3.

### La même vitrine sur S3 et CloudFront (palier 3)

| Poste | Prix | Pour Jaay |
|---|---|---|
| Stockage S3 (site d'environ 100 Ko, quelques Mo de photos) | 0,023 $ / Go-mois | moins de 0,001 $ |
| Requêtes S3 venant de CloudFront | 0,0004 $ / 1 000 GET | moins de 0,001 $ |
| CloudFront : sortie vers Internet et requêtes HTTPS | offre gratuite permanente : 1 To et 10 millions de requêtes par mois | 0 $ |
| **Total** | | **moins de 0,01 $ / mois** |

> **La phrase pour la preuve** : sur EC2, la vitrine coûtait environ 10 $ par mois, tout notre budget, même sans visiteur. Sur S3 et CloudFront, elle coûte moins d'un centime par mois, et on ne paie que ce qui est servi.

## Ce que le compte a vraiment coûté

Dépense réelle du 1er au 21 décembre 2026 (Cost Explorer, `aws ce get-cost-and-usage`) :

| Service | Coût |
|---|---|
| Amazon EC2, calcul (les instances des paliers 2, dont celles oubliées à Stockholm, voir le journal des incidents) | 1,2282 $ |
| Amazon VPC (adresses IPv4 publiques des instances) | 0,6488 $ |
| EC2, autres (volumes EBS) | 0,1139 $ |
| AWS Cost Explorer (requêtes de l'API, 0,01 $ l'une) | 0,0300 $ |
| Amazon Rekognition | 0,0140 $ |
| Amazon Bedrock (garde-fou et premiers appels au modèle) | 0,0033 $ |
| AWS Payment Cryptography | 0,0008 $ |
| Amazon S3 | 0,0007 $ |
| DynamoDB, Secrets Manager, EventBridge | 0,0000 $ |
| Taxes | 0,3700 $ |
| **Total** | **2,41 $, soit environ 1 450 F CFA** |

**Constats** :
- **Près de 98 % de la dépense hors taxes vient d'EC2** (1,99 $ sur 2,04 $). Ce sont les instances du palier 2, avec leurs adresses IP et leurs disques, y compris celle restée allumée à Stockholm. Tout ce qui est serverless coûte quelques centimes.
- Transcribe, Polly et Lambda n'apparaissent pas : leur usage reste dans l'offre gratuite.
- Cost Explorer coûte 0,01 $ par requête de l'API. Il vaut mieux lire la console Facturation que relancer le script.

## Coût d'un produit ajouté

| Étape | Service | Calcul | Coût |
|---|---|---|---|
| Reconnaissance de la photo | Rekognition | DetectLabels + DetectModerationLabels, 0,001 $ chacun | 0,0020 $ |
| Transcription du vocal | Transcribe | au moins 15 s facturées, à 0,024 $ la minute | 0,0060 $ |
| Description | Bedrock Nova Lite + garde-fou | environ 400 jetons d'entrée et 100 de sortie, puis 2 unités de texte contrôlées | 0,0004 $ |
| Fonctions, table, fichiers | Lambda, DynamoDB, S3 | quelques appels, écritures et dépôts | moins de 0,0001 $ |
| **Total** | | | **environ 0,0085 $, soit environ 5 F CFA** |

Une question à l'assistant coûte 0,00066 $ (0,4 F CFA), dont 90 % pour le garde-fou : voir `docs/mesures-assistant.md`.

## Et pour 40 vendeuses ?

Hypothèse : chaque vendeuse publie 10 produits par mois, et les clients posent 2 000 questions par mois.

| Poste | Calcul | Par mois |
|---|---|---|
| 400 produits ajoutés | 400 × 0,0085 $ | 3,40 $ |
| 2 000 questions | 2 000 × 0,00066 $ | 1,32 $ |
| Vitrine (S3, CloudFront) | dans l'offre gratuite de CloudFront | moins de 0,10 $ |
| Journaux CloudWatch | conservés 7 jours | moins de 0,10 $ |
| **Total** | | **environ 5 $, soit 3 000 F CFA par mois** |

**Ce qu'il faudrait changer** :
- **Contrôler seulement la question par le garde-fou**, et non la réponse : le poste « questions » est divisé par deux. La réponse reste bornée par le catalogue, et les prix viennent toujours de la table.
- **Garder les vocaux courts.** Transcribe facture au moins 15 secondes par fichier : un vocal de 5 s coûte autant qu'un vocal de 15 s.
- **Un code par vendeuse**, par exemple avec Amazon Cognito, au lieu d'un code partagé. Ce n'est pas une question de coût, mais de sécurité, dès qu'on passe à 40 vendeuses.
- **Demander l'accès à Bedrock à l'avance.** Les quotas d'un compte neuf bloquent toute l'IA générative : voir le mode secours dans `docs/palier-7.md`.

## Nettoyage et facture finale (PA8)

`bash scripts/nettoyer.sh` affiche d'abord tout ce qui serait supprimé. Rien n'est supprimé sans l'option `--executer`. Aperçu relevé le 21/12/2026 :

| Ce qui sera supprimé | Détail |
|---|---|
| Piles, de la dernière à la première | jaay-71-validation (6 ressources), jaay-70-bedrock (12), jaay-60-voix (10), jaay-50-vision (5), jaay-40-catalogue (13), jaay-30-vitrine (7) |
| Compartiments, vidés version par version | jaay-site (13 objets et versions), jaay-photos (130), jaay-artefacts (24) |
| Créé hors des piles | vocabulaire `jaay-marche`, paramètre `/jaay/code-vendeuse`, 5 tâches Transcribe `jaay.*`, groupe de sécurité `launch-wizard-1` à Stockholm |
| Gardé volontairement | budget `jaay-10-dollars` (gratuit) et utilisateurs IAM, supprimés en dernier par Harouna (HA10) |

Les compartiments sont vidés **anciennes versions et marqueurs de suppression compris**. Sinon, la suppression du compartiment des photos, qui est versionné, échoue.

**Après la démo** :
1. Lancer `bash scripts/nettoyer.sh --executer`.
2. Relancer `bash scripts/nettoyer.sh` : la liste des ressources étiquetées `Projet=jaay` doit être vide.
3. Relever la facture du mois dans la console Facturation, et la reporter ici.
4. Fermer les deux comptes créés par erreur avec l'inscription « projet » (voir le journal des incidents).

| Facture finale | Montant |
|---|---|
| Décembre 2026, après nettoyage | à relever après la démo |
