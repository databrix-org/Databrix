#!/bin/sh
# Creates a self-signed certificate once (kept in the state volume), then starts JupyterHub.
set -eu
state=/srv/jupyterhub/state
if [ ! -f "$state/tls.crt" ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 825 -subj "/CN=jupyter.localhost" \
    -addext "subjectAltName=DNS:jupyter.localhost,DNS:localhost,IP:127.0.0.1" \
    -keyout "$state/tls.key" -out "$state/tls.crt" 2>/dev/null
  chmod 600 "$state/tls.key"
fi
exec jupyterhub -f /srv/jupyterhub/jupyterhub_config.py
