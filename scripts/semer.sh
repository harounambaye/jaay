#!/usr/bin/env bash
# Charge le catalogue de départ (PA3) : donnees/produits-demo.json -> table jaay-produits, photos -> photos/<id>.jpg.
#
# Usage : bash scripts/semer.sh            # charge ou recharge les 10 produits de démonstration
#         bash scripts/semer.sh --retirer  # les enlève (fiches et photos), sans toucher aux autres produits
#
# Le script peut être relancé sans créer de doublon : chaque produit a un identifiant fixe (demo-01…),
# et put-item remplace la fiche existante. Il affiche le nombre de fiches demo- avant et après.
set -euo pipefail

REGION="us-east-1"
TABLE="jaay-produits"
RACINE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RACINE"
# Le premier Python qui marche vraiment (sous Windows, python3 peut n'être qu'un raccourci vers le Store)
PYTHON=""
for candidat in python3 python; do
  if command -v "$candidat" >/dev/null && "$candidat" -c "import sys" >/dev/null 2>&1; then PYTHON="$candidat"; break; fi
done
[ -n "$PYTHON" ] || { echo "Python 3 est nécessaire." >&2; exit 1; }
COMPTE="$(aws sts get-caller-identity --query Account --output text)"
PHOTOS="jaay-photos-$COMPTE"

compter() {
  aws dynamodb scan --table-name "$TABLE" --region "$REGION" --select COUNT \
    --filter-expression "begins_with(id, :d)" --expression-attribute-values '{":d":{"S":"demo-"}}' \
    --query Count --output text
}

# Une ligne par produit : id <TAB> photo <TAB> fichier de la fiche au format DynamoDB.
# La fiche passe par un fichier lu en UTF-8, et non par la ligne de commande : sous Windows, un
# argument accentué peut arriver abîmé (« sÃ©chÃ© », incident du palier 4).
export AWS_CLI_FILE_ENCODING=UTF-8
mkdir -p .build/semis
lignes() {
  "$PYTHON" - <<'FIN'
import json
with open("donnees/produits-demo.json", encoding="utf-8") as f:
    produits = json.load(f)["produits"]
for p in produits:
    fiche = {"id": {"S": p["id"]}, "statut": {"S": "publie"}, "prix": {"N": str(p["prix"])}}
    for champ in ("produit", "unite", "rayon", "vendeuse", "description"):
        fiche[champ] = {"S": p[champ]}
    chemin = f".build/semis/{p['id']}.json"
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(fiche, f, ensure_ascii=False)
    print(p["id"], p["photo"], chemin, sep="\t")
FIN
}

echo "Fiches demo- avant : $(compter)"

if [ "${1:-}" = "--retirer" ]; then
  lignes | tr -d '\r' | while IFS=$'\t' read -r id photo fiche; do
    aws dynamodb delete-item --table-name "$TABLE" --region "$REGION" --key "{\"id\":{\"S\":\"$id\"}}"
    aws s3 rm "s3://$PHOTOS/photos/$id.jpg" --region "$REGION" --only-show-errors
    echo "retiré : $id"
  done
else
  lignes | tr -d '\r' | while IFS=$'\t' read -r id photo fiche; do
    aws s3 cp "donnees/photos-test/$photo" "s3://$PHOTOS/photos/$id.jpg" \
      --content-type image/jpeg --region "$REGION" --only-show-errors
    aws dynamodb put-item --table-name "$TABLE" --region "$REGION" --item "file://$fiche"
    echo "chargé : $id"
  done
fi

echo "Fiches demo- après : $(compter)"
