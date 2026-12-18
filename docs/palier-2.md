# Palier 2 – Vitrine Jaay sur EC2

## 1. Objectif

Déployer une première version de la vitrine Jaay sur une instance Amazon EC2 afin de permettre aux visiteurs de consulter les produits des vendeuses.

## 2. Infrastructure déployée

L'infrastructure est créée avec AWS CloudFormation à partir du fichier `infra/20-ec2.yaml`.

Les ressources principales sont :
- Une instance Amazon EC2 de type `t4g.micro`.
- Une image Amazon Linux 2023 ARM64.
- Un serveur web Nginx.
- Un groupe de sécurité autorisant uniquement le trafic HTTP sur le port 80 en entrée.
- Un rôle IAM associé à l'instance avec la politique `AmazonSSMManagedInstanceCore`.

## 3. Déploiement de la vitrine

Le script UserData de CloudFormation permet :
- D'installer Nginx automatiquement.
- De récupérer le fichier `index.html` depuis la branche `fatou/palier-2-ec2` du dépôt GitHub.
- De télécharger les cinq images des produits.
- De démarrer et d'activer Nginx.

La vitrine présente cinq produits fictifs : mangues, bissap, wax, poivre et karité.

## 4. Accès et sécurité

L'accès à l'instance se fait avec AWS Systems Manager Session Manager, sans utiliser de clé SSH.

Le groupe de sécurité autorise :
- HTTP : TCP, port 80, source `0.0.0.0/0`.

Aucune règle entrante SSH sur le port 22 n'est configurée.

## 5. Vérifications effectuées

- La pile CloudFormation `jaay-palier-2` a été créée avec le statut `CREATE_COMPLETE`.
- La vitrine est accessible depuis un navigateur avec son adresse IP publique.
- Les cinq images des produits s'affichent.
- La connexion Session Manager fonctionne.
- `sudo systemctl is-active nginx` retourne `active`.
- `sudo systemctl is-enabled nginx` retourne `enabled`.

## 6. Fichiers concernés

- `infra/20-ec2.yaml`
- `vitrine/index.html`
- `vitrine/images/`

