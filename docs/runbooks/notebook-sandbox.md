# Local notebook sandbox (DHBW stand-in)

Databrix never runs notebooks. In production the course page links to DHBW's JupyterHub.
For local testing, [deploy/notebook-sandbox](../../deploy/notebook-sandbox/compose.yaml) runs a separate JupyterHub
that plays DHBW's role, so the full launch → work → export → upload loop can be rehearsed on one machine.

| | Local sandbox | Real DHBW |
| --- | --- | --- |
| URL | `https://jupyter.localhost:8443/jupyterhub/` | DHBW host, same `/jupyterhub/` base path |
| TLS | Self-signed, created on first start | Institutional certificate |
| Login | Any username + shared `SANDBOX_PASSWORD` | Institutional identities |
| Servers | One OS user, one folder per Hub user | DHBW's spawner, kernels, workspaces |

A German presenter script for showing this end to end is in [demo.de.md](demo.de.md).
It is a separate Compose project with its own network and volumes; Databrix does not mount or query it.
Never deploy it or reuse its password; it only proves the Databrix side of the integration.

## 1. Start the Hub

```bash
docker compose -f deploy/notebook-sandbox/compose.yaml up -d --build --wait
```

Open <https://jupyter.localhost:8443/jupyterhub/>. Accept the self-signed certificate warning once
(Chrome: Advanced → Proceed). Log in with any username, e.g. `student`, and password `local-notebook-password`
(override with `SANDBOX_PASSWORD` in `deploy/notebook-sandbox/.env`). JupyterLab opens with Python, pandas, matplotlib.

## 2. Allow the Hub in Databrix

In the repository-root `.env` set the hostname only (no scheme or port), then recreate the backend services:

```bash
NOTEBOOK_ALLOWED_HOSTS=jupyter.localhost
docker compose --profile local up -d --wait backend worker dispatcher
```

`restart` does not reread `.env`; `up -d` recreates containers whose configuration changed.

## 3. Configure the course (instructor)

1. Sign in as `instructor@example.invalid` and open `/de/courses/1/manage`.
2. Tab **Verwalten** (Manage): set *Notebook-Labor öffnen URL* to `https://jupyter.localhost:8443/jupyterhub/` and save.
3. Tab **Benutzer** (Users): click *Notebook-Labor öffnen: —* for the student; it changes to ✓.
   This records that "DHBW" granted access; in production confirm only after DHBW really did.

A team can override the course URL on the teams page, mirroring separate DHBW group servers.

## 4. Student journey

Sign in as `student@example.invalid`, open `/de/courses/1`; the pending notice becomes a launch link.
In JupyterLab, create or edit a notebook, then *File → Download* the `.ipynb` and upload it in the Databrix exercise.
The accepted upload is an immutable snapshot; later Hub edits do not change it.

## Operating the sandbox

| Goal | Command (from repository root) |
| --- | --- |
| Logs | `docker compose -f deploy/notebook-sandbox/compose.yaml logs -f hub` |
| Stop, keep work | `docker compose -f deploy/notebook-sandbox/compose.yaml stop` |
| Reset everything | `docker compose -f deploy/notebook-sandbox/compose.yaml down -v` (deletes notebooks and certificate) |

To avoid the browser warning, trust the certificate on macOS (optional):

```bash
docker compose -f deploy/notebook-sandbox/compose.yaml cp hub:/srv/jupyterhub/state/tls.crt /tmp/jupyter-localhost.crt
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain /tmp/jupyter-localhost.crt
```

## What this does and does not prove

Locally verified: Databrix gates (confirmation, URL, HTTPS + allowlist), the link, login, spawn and a Python kernel.
Not proven: DHBW identity mapping, spawner/resource limits, team sharing, storage and backups. Those remain
DHBW acceptance items ([authentication](authentication.md), [handoff](../handoff/current-state.md)).
