# Databrix implementation handoff

## Implemented

- No-src pnpm/Turborepo workspace; Next.js 16 interface and shared official shadcn primitives.
- Compass-inspired curriculum/sidebar/breadcrumb/TOC layout; original Compass reference is unchanged.
- Django remains persistence/auth/policy owner; preserved app label and all historical migrations.
- Multi-course staff/enrollment, trusted SSO callback, invitation or self-registered local accounts (acceptance by an admin or authorised instructor + verified email).
- Course/lesson/module authoring, Quill 2 formats/private inline images, progress, teams, support, admin and announcements.
- Staged private uploads, immutable checked acceptance, idempotent finalization, durable worker jobs.
- Submission roster/material/scale/deadline snapshots, exact-artifact previews/comparison, grade revision history.
- Explicit legacy grade baselines retain original scores/feedback without inventing a grader or grading time.
- Four private bucket responsibilities, private videos, migration inventory/copy/checksum reconciliation.
- Backed-up conversion of embedded/local lesson images; blocked unsafe saves prevent silent image loss.
- Production application images, local durable PostgreSQL/Redis/MinIO, same-origin unprivileged proxy.
- Scoped agent guides and automated Markdown/link/coverage/symlink/no-src checks.

## Verified locally

Verified on 2026-10-26 in the local checkout/isolated Docker environment:

| Check | Result |
| --- | --- |
| Backend regression suite | 39 passed on SQLite; 39 passed on PostgreSQL 17 |
| Frontend checks | TypeScript, lint, 3 unit tests passed |
| Browser journeys | 7 passed: learning, localization, submissions, authoring/images, grades, admin, mobile, MP4 |
| Accessibility | Axe checks passed on login, administration and accepted-receipt pages; progress value exposed |
| Production application images | Both multi-stage images built and served successfully as non-root processes |
| Storage acceptance | Signed PUT/GET, private access, CORS, ranges, conditional writes, checksums, version recovery passed on local MinIO |
| Persistence/recovery | Recreated PostgreSQL/Redis/MinIO/apps; fresh PostgreSQL restore and full referenced-object reconciliation passed |
| Record reconciliation | Fingerprints include all course models and stable durable-job identity/payload data |
| Legacy upgrade | IDs, password hashes, enrollment/progress, file references, team evidence and grade baselines preserved in populated fixture |
| Route rollout/rollback | Per-course switch and legacy reading rollback passed |
| Original source preservation | 155 archive/migration files compared byte-for-byte with the original revision |
| Documentation | 40 owned Markdown files pass line/link/guide/symlink/no-src checks |

Browser tests create demo records; this evidence does not establish real deployment reconciliation or provider readiness.

## Blocked before production rollout

- Restore and reconcile the actual deployment database and media, including ignored/untracked files.
- Complete selected real object endpoint acceptance, private policies, retention/version recovery and restore timing.
- Register the Shibboleth SP with DHBW/DFN-AAI, confirm attribute release; verify SMTP ([shibboleth](../runbooks/shibboleth.md)).
- Obtain instructor sign-off on imported course content and every relevant feature-parity row.
- Activate pilot courses and record an observed, schema-compatible rollback rehearsal.
- DHBW must adopt the Hub launch plugin (or an equivalent) and its public key; only the sandbox runs it today.
- DHBW must install the `databrix-submit` JupyterLab/server extension. The lab opens in its own tab, so the Hub
  can run on any HTTPS domain, independently of Databrix (branch with the embedded lab: `vintotan/guided-course-lab`).

## Known operational boundaries

- SSO public headers are stripped; a trusted restricted gateway path must be configured before enabling SSO.
- Local demo credentials/storage are development-only and must never be reused in production.
- Legacy destructive upload routes stay blocked; rollback supports legacy reading with new safe submission/grading.
- Historical shared file paths may already have lost old versions; migration flags rather than invents them.
- Git media is not evidence of the actual production media inventory.
- Course deletion with academic/assets references is intentionally blocked; unpublish instead.
- No production or provider state was changed by this local implementation.

## Local onboarding

The root README now starts with `bash scripts/preflight.sh` and `bash scripts/local.sh setup`.
Docker-only use needs Git and Docker; Node/pnpm/uv are for host development.
`local.sh start/stop/status/logs/rebuild` cover subsequent use; setup preserves an existing `.env`.
Both real preflight modes and Bash syntax pass; nine isolated CLI-fixture tests cover missing tools,
macOS CLI discovery outside PATH, stopped engines, configuration preservation, command ordering,
and refusal of remote/non-local initialization.
Real preflight/status also pass with a minimal macOS PATH that excludes Docker; Desktop CLI discovery succeeds.
These helper tests do not claim a fresh real-container initialization; CI now exercises that path.

## Image delivery

`images.yml` builds both runtime images on pull requests and pushes GHCR tags on `v*.*.*` releases.
`compose.production.yaml` replaces local builds with `DATABRIX_REGISTRY`/`DATABRIX_VERSION` images;
`deploy/production.env.example` is the server template. Merged Compose configuration (with and without
`compose.external.yaml`) was validated locally; the workflow and a registry pull have not run yet.

## Local notebook sandbox

`deploy/notebook-sandbox` (JupyterHub 5.5.5, JupyterLab 4.6.6) stands in for DHBW at `https://jupyter.localhost:8443/jupyterhub/`.
Verified 2026-11-22: HTTPS health, login, single-user spawn and Python kernel. DHBW provider acceptance remains open.
Local `storage` now uses the digest-pinned `pgsty/minio` rebuild; upstream MinIO images were no longer pullable.
`setup_demo_materials` (dev-only, read-only legacy mount) imported 21 Plotly/City-Car/Daimler Truck files locally;
students see materials, staff also see the two model solutions. Dataset ownership is unrecorded (see third-party).
Demo course 2 is now "Data Science" (`setup_dev_data` renames the old "Applied Notebook Projects" record).
Signed one-click launches open shared team servers (DockerSpawner sandbox, jupyter-collaboration) with materials
pulled by the Hub (missing files only); browser-verified 2026-11-23 incl. live co-editing and 403 across teams. Team 1 = student+student2, Team 2 = student3.
2026-11-24: course details page, guided start (intro video → alone/team → lab), lab opened in a new tab on the
Hub's own origin, flat current-exercise workspace opening its notebook, "Abgeben" JupyterLab extension, final
hand-ins with student solution comparison; verified by `LAB_E2E=1 pnpm test:e2e -- lab`.
Dashboard at /{locale} groups courses by level; team lobby (create/join, seats, staff size/lock/assign).
Shibboleth: own SP + Keycloak test IdP; real SAML login, @lehre allowlist and refusal verified locally 2026-11-23.
SP production trust (signed federation metadata or DHBW file) enforced; fresh-server key generation fixed (2026-11-23).
The sidebar footer is an account menu (profile, support, language, theme, sign-out); 7/7 browser tests pass.
`main` (dfef7c4) is fully contained in this branch; all its data files exist byte-identically under `legacy/data`.

## Continue here

Read [root guide](../../AGENTS.md), [architecture](../architecture/overview.md), [parity](../reference/feature-parity.md),
and [rollout](../runbooks/rollout.md), then the scoped AGENTS.md for the affected module.
Use the retained migrations and generated API contract; do not re-create the database or substitute browser-only permissions.

## Final verification record

Reproduce with the root README, `pnpm verify`, Django `test course`, `pnpm test:e2e`,
`scripts/storage_acceptance.py`, and `scripts/container_rehearsal.py --confirm-local-demo`.
The storage acceptance command requires an explicit isolated test bucket; never run rehearsals against production.
Implementation is proposed on `vintotan/databrix-platform` for review against `main`.
Remaining rollout work is tracked in [GitHub issue #2](https://github.com/databrix-org/Databrix/issues/2)
and its seven scoped child issues; merging the implementation does not complete provider/production acceptance.
