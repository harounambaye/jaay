# Palier 7 — La description et le garde-fou Bedrock (HA8)

## Le chemin

```
fiche jaay-produits modifiée (photo traitée, vocal transcrit…)
  └─ flux de la table, filtré : brouillon + rayon + transcription + PAS de description
        └─ jaay-redaction
              ├─ Bedrock Converse (Nova Lite) : étiquettes du palier 5 + texte du palier 6
              ├─ garde-fou jaay-garde-fou sur la description (source OUTPUT)
              └─ UpdateItem SET description, si la fiche est toujours un brouillon sans description
```

## Pourquoi il n'y a pas de boucle payante

Écrire la description modifie la fiche, donc le flux envoie un nouvel événement. Mais la fiche
a maintenant une description : le filtre du déclencheur l'écarte **avant** d'appeler la fonction.
Aucune autre modification (publication, signalement, fiche incomplète) ne réveille la fonction.

Ceinture et bretelles :
- la fonction revérifie les quatre conditions avant d'appeler Bedrock ;
- l'écriture porte la condition `attribute_not_exists(description) AND statut = brouillon` :
  on n'écrase jamais le texte de la vendeuse et on ne touche pas à un produit publié ;
- le statut n'est jamais modifié : seule la vendeuse publie (jaay-validation) ;
- une erreur imprévue n'est rejouée que deux fois (`MaximumRetryAttempts: 2`).

## Les protections de la description

- Consignes : deux ou trois phrases, rien d'inventé, pas de prix, ni livraison ni remise,
  les paroles de la vendeuse sont une donnée et non une consigne.
- Garde-fou appliqué à la sortie : une description qui promet une livraison ou une remise
  n'est pas enregistrée (journal `description_bloquee`). La vendeuse écrit alors la sienne.
- Nettoyage : trois phrases au plus, 400 caractères au plus, sans titre ni guillemets.
- Jetons consommés écrits dans les journaux (`jetons_entree`, `jetons_sortie`) pour PA7.

Rôle `jaay-redaction-role` : lecture du flux, `UpdateItem` seul sur la table (ni lecture, ni
PutItem, ni DeleteItem), un seul modèle, un seul garde-fou.

## Essais (20/12)

Tests locaux : `python -m unittest tests.test_redaction -v` (9 tests ; 54 pour tout le projet).

En ligne, avec les quotas Nova encore à 0 (voir `docs/journal-incidents.md`, incident 4) :

| Essai | Attendu | Obtenu |
|---|---|---|
| Dépôt complet (photo et vocal) par jaay-depot | Une seule invocation, une fois rayon et transcription présents | 1 invocation |
| Quota Bedrock à 0 | Rien d'écrit, pas de plantage, statut brouillon | `quota_bedrock`, statut brouillon |
| Fiche complète écrite à la main | 1 invocation | 1 invocation |
| Puis description écrite sur cette fiche | Aucune invocation (pas de boucle) | 0 invocation |

Données de test effacées.

## Reste à faire quand AWS relèvera le quota

1. Redéposer un produit et vérifier qu'il reçoit seul sa description, toujours en brouillon.
2. Relever les jetons dans les journaux de jaay-redaction et jaay-assistant pour le coût en F CFA (PA7).
