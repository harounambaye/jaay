# Palier 1 : le stagiaire et ses refus (PA1)

## L'utilisateur `stagiaire`

- Politiques : `ReadOnlyAccess`, `SignInLocalDevelopmentAccess` (pour `aws login`) et `IAMUserChangePassword`.
- Il est **hors du groupe `jaay-dev`**. Il n'a donc aucun droit d'écriture.
- Il n'a aucune clé d'accès : il se connecte par `aws login --profile stagiaire`.

## Ce qu'il peut faire et ce qui lui est refusé

Vérifié le 21/12/2026 avec le simulateur de politiques IAM (`aws iam simulate-principal-policy`), qui évalue les vraies politiques attachées à l'utilisateur :

| Action | Exemple | Décision |
|---|---|---|
| `s3:ListAllMyBuckets` | lister les compartiments | ✅ autorisé |
| `ec2:DescribeInstances` | lister les instances | ✅ autorisé |
| `dynamodb:Scan` | lire la table des produits | ✅ autorisé |
| `cloudformation:DescribeStacks` | lire les piles | ✅ autorisé |
| `s3:DeleteBucket` | supprimer un compartiment | ❌ refus implicite |
| `s3:PutObject` | déposer un fichier | ❌ refus implicite |
| `dynamodb:DeleteTable`, `dynamodb:PutItem` | supprimer la table, écrire un produit | ❌ refus implicite |
| `ec2:RunInstances`, `ec2:TerminateInstances` | lancer ou résilier une instance | ❌ refus implicite |
| `iam:CreateUser` | créer un utilisateur | ❌ refus implicite |
| `lambda:UpdateFunctionCode` | changer le code d'une fonction | ❌ refus implicite |
| `cloudformation:DeleteStack` | supprimer une pile | ❌ refus implicite |

## Pourquoi `AccessDenied`

Dans IAM, **tout est refusé par défaut**. Une action n'est permise que si une politique l'autorise explicitement. `ReadOnlyAccess` n'autorise que des actions de lecture (`List*`, `Describe*`, `Get*`…). Pour une suppression, aucune politique ne dit « oui » : c'est un **refus implicite**, et AWS répond `AccessDenied`. Le stagiaire voit tout, mais ne peut rien casser.

## Le test sur le poste, à rejouer par Papa

```bash
aws login --profile stagiaire                                  # ouvre le navigateur
aws s3 ls --profile stagiaire                                  # marche : liste les compartiments jaay-*
aws s3 rb s3://jaay-site-<compte> --profile stagiaire          # refusé : AccessDenied (s3:DeleteBucket)
aws dynamodb delete-table --table-name jaay-produits --profile stagiaire --region us-east-1   # refusé : AccessDenied
```

Le résultat attendu est le même que dans le tableau. Coller la sortie de la commande refusée ici, avec le message `AccessDenied`, comme preuve.

## Point faible trouvé : le stagiaire peut lire le code vendeuse

`ReadOnlyAccess` autorise `ssm:GetParameter`. Le paramètre `/jaay/code-vendeuse` est chiffré avec la clé gérée par AWS `aws/ssm`, mais la politique de cette clé autorise le déchiffrement à **tout utilisateur du compte** qui passe par SSM : condition `kms:ViaService = ssm.us-east-1.amazonaws.com` et `kms:CallerAccount` = notre compte. Le simulateur donne bien `ssm:GetParameter : allowed`.

**Conséquence** : un stagiaire en « lecture seule » peut lire le code des vendeuses en clair avec `aws ssm get-parameter --with-decryption`. Il pourrait alors déposer des produits et en publier.

**Correction proposée** : ajouter au stagiaire une politique de refus explicite. Un refus explicite l'emporte toujours sur une autorisation.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Deny",
    "Action": ["ssm:GetParameter", "ssm:GetParameters", "ssm:GetParametersByPath", "ssm:GetParameterHistory"],
    "Resource": "arn:aws:ssm:*:*:parameter/jaay/*"
  }]
}
```

Autre solution : chiffrer le paramètre avec une clé KMS du projet, dont la politique ne nomme que les rôles des fonctions.
