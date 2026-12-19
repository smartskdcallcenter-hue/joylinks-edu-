#!/usr/bin/env bash
# Run on the VM after the project files are uploaded to /opt/eduprep.
set -euo pipefail

sudo apt-get update -y
sudo apt-get install -y python3-venv python3-pip

sudo useradd --system --create-home --home-dir /opt/eduprep --shell /usr/sbin/nologin eduprep || true
sudo chown -R eduprep:eduprep /opt/eduprep

sudo -u eduprep python3 -m venv /opt/eduprep/.venv
sudo -u eduprep /opt/eduprep/.venv/bin/pip install --upgrade pip
sudo -u eduprep /opt/eduprep/.venv/bin/pip install -r /opt/eduprep/requirements.txt

sudo cp /opt/eduprep/deploy/eduprep.service /etc/systemd/system/eduprep.service
sudo systemctl daemon-reload
sudo systemctl enable --now eduprep

curl -fsS http://127.0.0.1:8000/api/health && echo
