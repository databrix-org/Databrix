# DHBW launch boundary

Read the [root guide](../../../../../AGENTS.md) first.

## Ownership and entry points
launch.py (gates, guided start intro/choose, signed launches + submit token), hub_api.py (current exercise's
materials for the Hub; workspace hand-in endpoint).

## Contracts and invariants
Require enrolled/staff access (automatic with a launch key; staff may block; plain links need confirmation), HTTPS and host allowlist. Students only get their own team; staff may name a team.
Tokens are Ed25519, short-lived and POSTed, never in URLs or logs. Materials: only the current exercise's notebook,
Python and data files, flat; never media or the assessment bucket. Hand-ins use the 12 h submit token (own team only).
The Hub plugin (deploy/notebook-sandbox/databrix_hub) provisions servers; Databrix never writes workspaces or reads the Hub DB.

## Verification
backend authorization tests; provider/operator acceptance.
Run commands from the repository root; "backend course.tests" means the root-guide Django test command.

## Pitfalls
Do not interpret local verification as production/provider acceptance.
Update the feature matrix and handoff for workflow changes; keep this guide below 150 lines.
