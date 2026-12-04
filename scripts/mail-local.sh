#!/usr/bin/env bash
# LOCAL ONLY: send Databrix email to the Mailpit container (compose profile local) instead of the console.
# Inbox: http://localhost:8025. Writes only the EMAIL_* transport settings into .env; nothing secret is involved.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -f .env ]] || { echo "Create .env first (cp .env.example .env)" >&2; exit 1; }
python3 - .env <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
wanted = {
    "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "EMAIL_HOST": "mailpit",
    "EMAIL_PORT": "1025",
    "EMAIL_USE_TLS": "false",
    "EMAIL_HOST_USER": "",
    "EMAIL_HOST_PASSWORD": "",
}
lines = [l for l in path.read_text().splitlines() if l.split("=", 1)[0] not in wanted]
path.write_text("\n".join(lines + [f"{k}={v}" for k, v in wanted.items()]) + "\n")
PY
echo "Mail settings written to .env. Next:"
echo "  docker compose --profile local up -d --wait   (add --profile sso if you use Shibboleth)"
echo "  open http://localhost:8025"
