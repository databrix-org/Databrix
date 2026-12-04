# Container delivery

Read the [root guide](../AGENTS.md) first.

## Ownership and entry points
backend.Dockerfile, web.Dockerfile, nginx.conf, production.env.example, ../compose.yaml,
../compose.production.yaml (registry images, no server builds), ../.github/workflows/images.yml.
Human guide: [Docker images](../docs/runbooks/docker.md).
shibboleth/: Databrix's Shibboleth SP (compose profile sso); only it may reach the SSO callback.
sso-sandbox/: local-only Keycloak test IdP for @lehre accounts ([guide](../docs/runbooks/shibboleth.md)).
nginx-local.d/: local-only nginx routes (sandbox Hub under the Databrix origin for the embedded lab); production
removes the mount in compose.production.yaml.
notebook-sandbox/: local-only DHBW JupyterHub stand-in, separate Compose project; never deploy or link its
volumes/network to Databrix ([guide](../docs/runbooks/notebook-sandbox.md)).

## Contracts and invariants
No secrets/legacy files in contexts. Non-root runtime and one-off migrations. Public ingress strips identity headers; trusted SSO integration requires a restricted path.

## Verification
docker compose config; docker compose build; scripts/container_rehearsal.py.
Run commands from the repository root; "backend course.tests" means the root-guide Django test command.

## Pitfalls
Do not interpret local verification as production/provider acceptance.
Update the feature matrix and handoff for workflow changes; keep this guide below 150 lines.
