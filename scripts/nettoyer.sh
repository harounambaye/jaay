#!/usr/bin/env bash
# Nettoyage de fin de projet (PA8) : supprime tout ce que Jaay a créé dans le compte.
#
# Usage : bash scripts/nettoyer.sh             # affiche seulement ce qui serait supprimé
#         bash scripts/nettoyer.sh --executer  # supprime pour de vrai
#
# Ordre :
#  1. les piles CloudFormation, de la dernière à la première (80, 71, 70, 60, 50, 40), qui emportent les fonctions,
#     les rôles, la table, le garde-fou et les journaux ;
#  2. les compartiments site et photos, vidés version par version, puis la pile 30 (CloudFront et les deux
#     compartiments) : un compartiment versionné qui garde d'anciennes versions ne peut pas être supprimé ;
#  3. ce qui a été créé hors des piles : compartiment des artefacts (deployer.sh), vocabulaire jaay-marche
#     (vocabulaire.sh), paramètre /jaay/code-vendeuse, tâches Transcribe jaay.*, groupe de sécurité
#     launch-wizard-1 laissé à Stockholm par l'instance EC2 du palier 2.
# Ne touche pas : le budget jaay-10-dollars (gratuit, utile jusqu'à la dernière facture) ni les utilisateurs
# IAM, que Harouna supprime en dernier (HA10).
set -euo pipefail

REGION="us-east-1"
EXECUTER=false
[ "${1:-}" = "--executer" ] && EXECUTER=true
COMPTE="$(aws sts get-caller-identity --query Account --output text | tr -d '\r')"
# Sous Git Bash (Windows), « /jaay/code-vendeuse » serait changé en chemin Windows : on coupe cette conversion.
export MSYS_NO_PATHCONV=1
RACINE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$RACINE"
TRAVAIL=".build/nettoyage"           # chemin relatif : compris aussi par la CLI AWS sous Windows
mkdir -p "$TRAVAIL"

PYTHON=""
for candidat in python3 python; do
  if command -v "$candidat" >/dev/null && "$candidat" -c "import sys" >/dev/null 2>&1; then PYTHON="$candidat"; break; fi
done
[ -n "$PYTHON" ] || { echo "Python 3 est nécessaire." >&2; exit 1; }

etape() { echo; echo "== $*"; }
faire() {                       # affiche la commande ; ne la lance qu'avec --executer
  if $EXECUTER; then "$@"; else echo "   (à faire) $*"; fi
}
existe_pile() { aws cloudformation describe-stacks --stack-name "$1" --region "$REGION" >/dev/null 2>&1; }

supprimer_pile() {
  local pile="$1"
  if ! existe_pile "$pile"; then echo "   $pile : absente"; return; fi
  echo "   $pile : $(aws cloudformation describe-stack-resources --stack-name "$pile" --region "$REGION" \
    --query 'length(StackResources)' --output text | tr -d '\r') ressources"
  faire aws cloudformation delete-stack --stack-name "$pile" --region "$REGION"
  faire aws cloudformation wait stack-delete-complete --stack-name "$pile" --region "$REGION"
}

# Vide un compartiment, anciennes versions et marqueurs de suppression compris, par lots de 1 000.
vider() {
  local seau="$1"
  if ! aws s3api head-bucket --bucket "$seau" >/dev/null 2>&1; then echo "   $seau : absent"; return; fi
  aws s3api list-object-versions --bucket "$seau" --output json > "$TRAVAIL/versions.json"
  local nombre
  nombre="$("$PYTHON" - "$TRAVAIL" <<'FIN' | tr -d '\r'
import json, os, sys
travail = sys.argv[1]
with open(os.path.join(travail, "versions.json"), encoding="utf-8") as f:
    texte = f.read().strip()
donnees = json.loads(texte) if texte else {}
objets = [{"Key": o["Key"], "VersionId": o["VersionId"]}
          for o in (donnees.get("Versions") or []) + (donnees.get("DeleteMarkers") or [])]
for ancien in [n for n in os.listdir(travail) if n.startswith("lot-")]:
    os.remove(os.path.join(travail, ancien))
for i in range(0, len(objets), 1000):
    with open(os.path.join(travail, f"lot-{i // 1000:03d}.json"), "w", encoding="utf-8") as f:
        json.dump({"Objects": objets[i:i + 1000], "Quiet": True}, f)
print(len(objets))
FIN
)"
  echo "   $seau : $nombre objets et versions à effacer"
  for lot in "$TRAVAIL"/lot-*.json; do
    [ -e "$lot" ] || continue
    faire aws s3api delete-objects --bucket "$seau" --delete "file://$lot" --output text
  done
}

$EXECUTER && echo "MODE EXÉCUTION : les ressources vont être supprimées." \
          || echo "Aperçu seulement : rien n'est supprimé. Relancer avec --executer pour agir."
echo "Compte $COMPTE, région $REGION"

etape "1. Piles applicatives, de la dernière à la première"
for pile in jaay-80-observabilite jaay-71-validation jaay-70-bedrock jaay-60-voix jaay-50-vision jaay-40-catalogue; do
  supprimer_pile "$pile"
done

etape "2. Compartiments de la vitrine et des photos, puis la pile 30"
vider "jaay-site-$COMPTE"
vider "jaay-photos-$COMPTE"
supprimer_pile jaay-30-vitrine

etape "3. Ce qui a été créé hors des piles"
vider "jaay-artefacts-$COMPTE"
if aws s3api head-bucket --bucket "jaay-artefacts-$COMPTE" >/dev/null 2>&1; then
  faire aws s3api delete-bucket --bucket "jaay-artefacts-$COMPTE" --region "$REGION"
fi
if aws transcribe get-vocabulary --vocabulary-name jaay-marche --region "$REGION" >/dev/null 2>&1; then
  echo "   vocabulaire jaay-marche"
  faire aws transcribe delete-vocabulary --vocabulary-name jaay-marche --region "$REGION"
fi
for tache in $(aws transcribe list-transcription-jobs --job-name-contains jaay --region "$REGION" \
                 --query 'TranscriptionJobSummaries[].TranscriptionJobName' --output text | tr -d '\r'); do
  echo "   tâche Transcribe $tache"
  faire aws transcribe delete-transcription-job --transcription-job-name "$tache" --region "$REGION"
done
if aws ssm get-parameter --name /jaay/code-vendeuse --region "$REGION" >/dev/null 2>&1; then
  echo "   paramètre /jaay/code-vendeuse"
  faire aws ssm delete-parameter --name /jaay/code-vendeuse --region "$REGION"
fi
for groupe in $(aws ec2 describe-security-groups --region eu-north-1 --filters Name=group-name,Values=launch-wizard-1 \
                  --query 'SecurityGroups[].GroupId' --output text 2>/dev/null | tr -d '\r'); do
  echo "   groupe de sécurité launch-wizard-1 ($groupe) à Stockholm"
  faire aws ec2 delete-security-group --group-id "$groupe" --region eu-north-1
done

etape "4. Contrôle : ressources encore étiquetées Projet=jaay"
aws resourcegroupstaggingapi get-resources --tag-filters Key=Projet,Values=jaay --region "$REGION" \
  --query 'ResourceTagMappingList[].ResourceARN' --output text | tr '\t' '\n' | sed 's/^/   /'
$EXECUTER || echo "   (avant exécution, la liste ci-dessus est normale)"
echo
echo "Restent volontairement : le budget jaay-10-dollars et les utilisateurs IAM (HA10, en dernier)."
