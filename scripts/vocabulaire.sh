#!/usr/bin/env bash
# Crée ou met à jour le vocabulaire Transcribe « jaay-marche » à partir de donnees/vocabulaire.txt.
#   bash scripts/vocabulaire.sh
# Le fichier passe par le compartiment d'artefacts : Transcribe ne lit un vocabulaire que depuis S3.
set -euo pipefail

REGION=us-east-1
NOM=jaay-marche
COMPTE=$(aws sts get-caller-identity --query Account --output text)
CIBLE="s3://jaay-artefacts-${COMPTE}/vocabulaire/vocabulaire.txt"

aws s3 cp donnees/vocabulaire.txt "$CIBLE" --region "$REGION" --only-show-errors

if aws transcribe get-vocabulary --vocabulary-name "$NOM" --region "$REGION" >/dev/null 2>&1; then
  aws transcribe update-vocabulary --vocabulary-name "$NOM" --language-code fr-FR \
    --vocabulary-file-uri "$CIBLE" --region "$REGION" >/dev/null
  echo "Vocabulaire $NOM mis à jour."
else
  aws transcribe create-vocabulary --vocabulary-name "$NOM" --language-code fr-FR \
    --vocabulary-file-uri "$CIBLE" --tags Key=Projet,Value=jaay --region "$REGION" >/dev/null
  echo "Vocabulaire $NOM créé."
fi

echo "Préparation (une à quelques minutes)…"
while true; do
  ETAT=$(aws transcribe get-vocabulary --vocabulary-name "$NOM" --region "$REGION" --query VocabularyState --output text)
  case "$ETAT" in
    READY)  echo "Prêt."; break ;;
    FAILED) aws transcribe get-vocabulary --vocabulary-name "$NOM" --region "$REGION" --query FailureReason --output text; exit 1 ;;
    *)      sleep 10 ;;
  esac
done
