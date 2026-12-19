#!/usr/bin/env bash
# Local orchestrator (run from this repo on Windows/Git Bash with gcloud on PATH).
# Creates the VM, uploads the app bundle and configures HTTPS + basic auth.
set -euo pipefail

PROJECT="${PROJECT:-eduprep-2026}"
REGION="${REGION:-us-central1}"
ZONE="${ZONE:-us-central1-a}"
INSTANCE="${INSTANCE:-eduprep}"
MACHINE="${MACHINE:-e2-micro}"
DISK="${DISK:-30GB}"
TARBALL="${TARBALL:-$HOME/AppData/Local/Temp/eduprep-deploy.tar.gz}"
SITE_USER="${SITE_USER:-eduprep}"
SITE_PASS="${SITE_PASS:?SITE_PASS env var is required}"

gcloud config set project "$PROJECT"
gcloud services enable compute.googleapis.com

if ! gcloud compute addresses describe eduprep-ip --region="$REGION" >/dev/null 2>&1; then
  gcloud compute addresses create eduprep-ip --region="$REGION"
fi
IP="$(gcloud compute addresses describe eduprep-ip --region="$REGION" --format='value(address)')"
DOMAIN="$(echo "$IP" | tr '.' '-').nip.io"
echo "Static IP: $IP  ->  https://$DOMAIN"

if ! gcloud compute instances describe "$INSTANCE" --zone="$ZONE" >/dev/null 2>&1; then
  gcloud compute instances create "$INSTANCE" \
    --zone="$ZONE" --machine-type="$MACHINE" \
    --image-family=debian-12 --image-project=debian-cloud \
    --boot-disk-size="$DISK" --boot-disk-type=pd-standard \
    --address="$IP" --tags=http-server,https-server
fi

gcloud compute scp "$TARBALL" "$INSTANCE:/tmp/eduprep-deploy.tar.gz" --zone="$ZONE"
gcloud compute ssh "$INSTANCE" --zone="$ZONE" --command \
  "sudo mkdir -p /opt/eduprep && sudo tar -xzf /tmp/eduprep-deploy.tar.gz -C /opt/eduprep && sudo bash /opt/eduprep/deploy/setup-vm.sh"
gcloud compute ssh "$INSTANCE" --zone="$ZONE" --command \
  "sudo bash /opt/eduprep/deploy/setup-caddy.sh '$DOMAIN' '$SITE_USER' '$SITE_PASS'"

echo "Done: https://$DOMAIN  (user $SITE_USER)"
echo "Admin setup: gcloud compute ssh $INSTANCE --zone=$ZONE -- -L 8000:localhost:8000  then open http://localhost:8000/#/admin"
