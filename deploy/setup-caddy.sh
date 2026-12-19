#!/usr/bin/env bash
# Run on the VM as root: sets up Caddy with automatic HTTPS and basic auth.
# Usage: setup-caddy.sh <domain> <user> <password>
set -euo pipefail

DOMAIN="$1"
SITE_USER="$2"
SITE_PASS="$3"

apt-get install -y debian-keyring debian-archive-keyring apt-transport-https curl gnupg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
apt-get update -y
apt-get install -y caddy

HASH="$(caddy hash-password --plaintext "$SITE_PASS")"

write_config() {
  local directive="$1"
  cat > /etc/caddy/Caddyfile <<EOF
$DOMAIN {
	encode zstd gzip
	$directive {
		$SITE_USER $HASH
	}
	reverse_proxy 127.0.0.1:8000
}
EOF
}

write_config basic_auth
if ! caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1; then
  write_config basicauth
fi

systemctl reload caddy || systemctl restart caddy
systemctl is-active --quiet caddy && echo "caddy active for $DOMAIN"
