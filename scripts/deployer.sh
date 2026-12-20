#!/usr/bin/env bash
# Déploie un lot CloudFormation de Jaay.
#
# Usage : bash scripts/deployer.sh <lot> [Cle=Valeur ...]
# Exemple : bash scripts/deployer.sh 40-catalogue
#           bash scripts/deployer.sh 30-vitrine NomParametre=valeur
#
# Le lot <lot> correspond au modèle infra/<lot>.yaml et à la pile jaay-<lot>.
set -euo pipefail

REGION="us-east-1"
ETIQUETTE="Projet=jaay"

if [ $# -lt 1 ]; then
  echo "Usage : bash scripts/deployer.sh <lot> [Cle=Valeur ...]" >&2
  exit 1
fi

LOT="$1"
shift

RACINE="$(cd "$(dirname "$0")/.." && pwd)"
MODELE="$RACINE/infra/$LOT.yaml"
EMPAQUETE="$RACINE/.build/$LOT.packaged.yaml"
PILE="jaay-$LOT"

if [ ! -f "$MODELE" ]; then
  echo "Modèle introuvable : infra/$LOT.yaml" >&2
  exit 1
fi

COMPTE="$(aws sts get-caller-identity --query Account --output text)"
ARTEFACTS="jaay-artefacts-$COMPTE"

# 1. Le compartiment des artefacts, créé une seule fois.
if ! aws s3api head-bucket --bucket "$ARTEFACTS" >/dev/null 2>&1; then
  echo "Création du compartiment $ARTEFACTS"
  aws s3api create-bucket --bucket "$ARTEFACTS" --region "$REGION" >/dev/null
  aws s3api put-public-access-block --bucket "$ARTEFACTS" \
    --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
  aws s3api put-bucket-tagging --bucket "$ARTEFACTS" --tagging "TagSet=[{Key=Projet,Value=jaay}]"
fi

# 2. Empaqueter : le code des fonctions part dans le compartiment des artefacts.
mkdir -p "$RACINE/.build"
aws cloudformation package \
  --region "$REGION" \
  --template-file "$MODELE" \
  --s3-bucket "$ARTEFACTS" \
  --s3-prefix "$LOT" \
  --output-template-file "$EMPAQUETE" >/dev/null

# 3. Déployer la pile, avec l'étiquette posée sur toutes ses ressources.
PARAMETRES=()
if [ $# -gt 0 ]; then
  PARAMETRES=(--parameter-overrides "$@")
fi

aws cloudformation deploy \
  --region "$REGION" \
  --template-file "$EMPAQUETE" \
  --stack-name "$PILE" \
  --capabilities CAPABILITY_NAMED_IAM \
  --tags "$ETIQUETTE" \
  --no-fail-on-empty-changeset \
  "${PARAMETRES[@]}"

echo "Pile $PILE déployée. Sorties :"
aws cloudformation describe-stacks --region "$REGION" --stack-name "$PILE" \
  --query "Stacks[0].Outputs" --output table
