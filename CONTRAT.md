# Contrat de l'équipe Jaay

Ces choix valent pour les trois membres. Personne ne les change seul : une modification passe par une pull request sur ce fichier, validée par Harouna.

## Choix techniques

| Sujet | Décision | Raison |
|---|---|---|
| Compte AWS | Un compte classique (inscription « advanced », offre payante), dont le numéro n'est pas écrit dans le dépôt | Les comptes « projet » de la nouvelle inscription n'ont ni racine ni utilisateurs IAM de console |
| Région | `us-east-1` (Virginie du Nord) pour tout | Nova Lite y est servi dans la région même |
| Modèle Bedrock | `amazon.nova-lite-v1:0`, lu dans la variable `MODELE_ID` | Peu coûteux, et remplaçable sans toucher au code |
| Code | Python 3.13 pour les fonctions ; HTML, CSS et JavaScript simples pour les pages | Aucune dépendance à installer |
| Déploiement | Un modèle CloudFormation par lot, lancé par `scripts/deployer.sh` | Chacun a ses fichiers, peu de conflits, tout se supprime proprement |
| Noms | Tout commence par `jaay-` | Droits IAM et nettoyage plus simples |
| Étiquette | `Projet=jaay` sur chaque ressource | Suivi des coûts |
| Journaux | Conservation de 7 jours | Limite la facture |

## Chemin d'un produit

1. La vendeuse prend une photo et enregistre un vocal. La page demande deux autorisations de dépôt à `jaay-depot`.
2. Les deux fichiers arrivent dans le compartiment des photos, sous `entrees/`, avec le même identifiant de produit.
3. La photo déclenche `jaay-vision` : Rekognition propose un rayon et le produit est créé en `brouillon`.
4. Le vocal déclenche `jaay-transcription`, puis `jaay-extraction` : le nom, le prix et l'unité complètent le même brouillon.
5. Quand le rayon et la transcription sont présents, `jaay-redaction` demande une description à Bedrock.
6. La vendeuse relit, corrige et publie avec `jaay-validation`. C'est le seul passage vers `publie`.
7. Le produit apparaît sur la vitrine par `jaay-catalogue`, et `jaay-assistant` peut le citer.

## Fichiers dans S3

- Photo déposée : `entrees/photos/<vendeuse>/<id>.jpg`
- Vocal déposé : `entrees/vocaux/<vendeuse>/<id>.<extension>`
- Transcription : `transcriptions/<id>.json`
- Photo publiée : `photos/<id>.jpg`, seul préfixe que CloudFront peut lire dans ce compartiment

## Table `jaay-produits`, clé `id`

| Champ | Écrit par | Valeur |
|---|---|---|
| `id`, `vendeuse`, `photo` | `jaay-vision` | Lus dans le chemin du fichier |
| `rayon`, `etiquettes`, `confiance` | `jaay-vision` | Un des cinq rayons, étiquettes de Rekognition, score |
| `transcription`, `produit`, `prix`, `unite` | `jaay-extraction` | `prix` est un nombre en F CFA |
| `description` | `jaay-redaction` | Deux ou trois phrases |
| `statut` | `jaay-vision`, `jaay-extraction`, `jaay-validation` | `brouillon`, `signale` ou `publie` |

La photo et le vocal peuvent arriver dans n'importe quel ordre. Chaque fonction utilise donc `UpdateItem` sur ses seuls champs, jamais `PutItem`, qui effacerait le travail de l'autre. Le statut `brouillon` est posé avec `if_not_exists`.

Les cinq rayons : `fruits-legumes`, `epices`, `tissus`, `artisanat`, `cosmetiques`.

## Fonctions appelées par les pages

| Fonction | Appel | Réponse | Responsable |
|---|---|---|---|
| `jaay-catalogue` | `GET` | Produits publiés | Harouna |
| `jaay-depot` | `POST` avec le code vendeuse | `id` et autorisations de dépôt | Harouna |
| `jaay-validation` | `GET` et `PUT` avec le code vendeuse | Brouillons, puis produit publié | Fatou |
| `jaay-assistant` | `POST` avec la question | Réponse et produits cités | Harouna |

**Appel de `jaay-depot`.** `POST`, en-têtes `content-type: application/json` et `x-code-vendeuse: <code>`, corps `{"vendeuse": "awa", "format_vocal": "webm"}`. Le nom de vendeuse s'écrit en minuscules, chiffres et tirets. Formats de vocal acceptés : `webm` (Android), `mp4` ou `m4a` (iPhone), `ogg`, `mp3`, `wav`. Réponse : `{"id", "expire_dans", "photo": {"url", "fields"}, "vocal": {"url", "fields"}}`. Pour chaque fichier, la page envoie un formulaire `POST` vers `url`, avec tous les `fields`, puis le fichier dans un dernier champ `file`. La photo doit être un JPEG. Chaque autorisation est valable 5 minutes, pour 5 Mo au plus.

Les adresses de fonctions sont publiques. Le code vendeuse protège donc le dépôt et la validation. Il est rangé dans SSM Parameter Store sous `/jaay/code-vendeuse`, jamais dans Git.

## Qui possède quels fichiers

| Dossier ou fichier | Responsable |
|---|---|
| `README.md`, `CONTRAT.md`, `.github/`, `.githooks/`, `.claude/`, `iam/` | Harouna |
| `infra/40-catalogue.yaml`, `60-voix.yaml`, `70-bedrock.yaml` | Harouna |
| `lambdas/catalogue`, `depot`, `transcription`, `extraction`, `redaction`, `assistant` | Harouna |
| `scripts/deployer.sh` | Harouna |
| `tests/` (tests locaux des fonctions et page de test, hors vitrine) | Harouna |
| `infra/20-ec2.yaml`, `30-vitrine.yaml`, `50-vision.yaml`, `71-validation.yaml` | Fatou |
| `lambdas/vision` (sauf `rayons.json`), `lambdas/validation` | Fatou |
| `vitrine/` | Fatou |
| `donnees/`, `lambdas/vision/rayons.json` | Papa |
| `scripts/semer.sh`, `vocabulaire.sh`, `comparer_vocabulaire.py`, `nettoyer.sh` | Papa |
| `docs/palier-N.md` | Le membre qui présente la preuve du palier |
| `docs/couts.md`, `docs/mesures-*.md`, `docs/palier-1-refus.md` | Papa |

## Règles Git

Personne ne pousse sur `main`. Chacun travaille sur ses propres branches, nommées `prenom/palier-N-sujet`, ouvre une pull request, et seul Harouna merge avec « Squash and merge ».

1. Partir d'un `main` à jour : `git switch main`, `git pull`, `git switch -c prenom/palier-N-sujet`.
2. Faire des commits courts, en français, sur ses propres fichiers.
3. Avant la pull request : `git fetch origin`, `git merge origin/main`, `git push -u origin <branche>`.
4. Ouvrir la pull request vers `main` avec le numéro de tâche et une capture de la preuve.
5. Harouna relit, teste, puis merge. La branche est supprimée.

Juste après avoir cloné le dépôt, chacun active le filtre des commits :

```
git config core.hooksPath .githooks
```

Aucune mention de Claude dans les commits ni dans les pull requests : `.claude/settings.json` coupe l'attribution, et `.githooks/commit-msg` refuse un message qui en contiendrait une.

## Un seul compte AWS pour trois

- Un lot CloudFormation n'est déployé que par son responsable, depuis sa branche.
- Après chaque merge, Harouna redéploie le lot depuis `main`.
- Rien ne se crée à la main dans la console, sauf le palier 1. Une ressource créée à la main échappe au nettoyage.
