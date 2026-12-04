#!/usr/bin/env bash
# LOCAL ONLY: enable Shibboleth login against the test IdP (deploy/sso-sandbox) without printing secrets.
# Writes SSO_ENABLED=true, a random SSO_GATEWAY_SECRET and SSO_EMAIL_DOMAINS=lehre.dhbw-stuttgart.de into .env.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env ]] || { echo "Create .env first (cp .env.example .env)" >&2; exit 1; }
secret=$(openssl rand -base64 48 | tr -d '\n/+=' | cut -c1-48)
python3 - .env "$secret" <<'PY'
import sys
from pathlib import Path

path, secret = Path(sys.argv[1]), sys.argv[2]
wanted = {"SSO_ENABLED": "true", "SSO_EMAIL_DOMAINS": "lehre.dhbw-stuttgart.de"}
lines = path.read_text().splitlines()
if not any(l.startswith("SSO_GATEWAY_SECRET=") and len(l) > 50 for l in lines):
    wanted["SSO_GATEWAY_SECRET"] = secret  # keep an existing strong secret
lines = [l for l in lines if l.split("=", 1)[0] not in wanted]
path.write_text("\n".join(lines + [f"{k}={v}" for k, v in wanted.items()]) + "\n")
PY
echo "SSO settings written to .env (secret not shown). Next:"
echo "  docker compose -f deploy/sso-sandbox/compose.yaml up -d --wait"
echo "  docker compose --profile local --profile sso up -d --build --wait"
