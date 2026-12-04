#!/usr/bin/env bash
# LOCAL ONLY: create the signed-launch key pair and write it into both env files without printing it.
#   .env                              NOTEBOOK_LAUNCH_PRIVATE_KEY (Databrix signs launches)
#   deploy/notebook-sandbox/.env      DATABRIX_LAUNCH_PUBLIC_KEY  (sandbox Hub verifies them)
# Also lets the sandbox Hub reach Databrix as host.docker.internal. Use --rotate to replace existing keys.
set -euo pipefail
cd "$(dirname "$0")/.."
hub_env=deploy/notebook-sandbox/.env
[[ -f .env ]] || { echo "Create .env first (cp .env.example .env)" >&2; exit 1; }
if grep -q '^NOTEBOOK_LAUNCH_PRIVATE_KEY=.' .env && [[ "${1:-}" != "--rotate" ]]; then
  echo "Keys already configured; pass --rotate to replace them" >&2
  exit 0
fi
pair=$(docker compose run --rm -T --no-deps backend python manage.py generate_notebook_launch_key)
private=$(grep '^NOTEBOOK_LAUNCH_PRIVATE_KEY=' <<<"$pair")
public=$(grep '^DATABRIX_LAUNCH_PUBLIC_KEY=' <<<"$pair")
umask 077
touch "$hub_env"
python3 - .env "$hub_env" "$private" "$public" <<'PY'
import sys
from pathlib import Path


def put(path, line):
    key = line.split("=", 1)[0]
    lines = [l for l in Path(path).read_text().splitlines() if not l.startswith(key + "=")]
    Path(path).write_text("\n".join(lines + [line]) + "\n")


env, hub_env, private, public = sys.argv[1:]
put(env, private)
put(hub_env, public)
lines = Path(env).read_text().splitlines()
for i, l in enumerate(lines):
    if l.startswith("ALLOWED_HOSTS=") and "host.docker.internal" not in l.split("=", 1)[1].split(","):
        lines[i] = l.rstrip(",") + ",host.docker.internal"
Path(env).write_text("\n".join(lines) + "\n")
PY
echo "Launch keys written to .env and $hub_env (not shown). Next:"
echo "  docker compose --profile local up -d --wait"
echo "  docker compose -f deploy/notebook-sandbox/compose.yaml up -d --build --wait"
