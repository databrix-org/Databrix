# Reference sources and licensing

The frontend is a Databrix implementation informed by Compass navigation, lesson layout, and table-of-contents behavior.
It imports no Compass course/interview media or unrelated demo teaching content.
The original reference at `/Users/tinvotan/Projects/compass-ts` is left unchanged.
Compass's Tailwind Plus license is retained verbatim in [COMPASS-LICENSE.md](../../licenses/COMPASS-LICENSE.md).

The shared primitives are vendored from the official shadcn new-york-v4 registry and adapted to workspace imports/tokens.
Upstream license: [SHADCN-LICENSE.txt](../../licenses/SHADCN-LICENSE.txt).
The package layout follows next-forge's design-system pattern; unrelated next-forge services are not copied.
The scoped-documentation pattern is inspired by Streamify; Databrix's canonical file is AGENTS.md.

`legacy/homepage` retains original marketing/legal sources for traceability.
`legacy/data` preserves old tracked and ignored working files; it is not included in application image contexts.
Obsolete tests are archived as historical evidence and replaced by discoverable policy/storage/migration tests.
Retained archives and third-party license files are excluded from the owned Markdown length rule.

## Container images

Local mail capture (`mailpit`, `local` profile only) uses `axllent/mailpit` v1.34.0 (MIT), pinned by digest, version
check disabled; it is never started in production.
Local object storage (`storage`, `local` profile only) uses `pgsty/minio`, a community rebuild of MinIO's AGPLv3 source,
pinned by digest in `compose.yaml`. Upstream `minio/minio` and `quay.io/minio/minio` images were no longer pullable
as of 2026-11-22. The service is never started in production, and no MinIO code ships in Databrix images.

The notebook sandbox (local only) uses `jupyterhub/jupyterhub` and `quay.io/jupyter/scipy-notebook` (BSD-3-Clause),
pinned by digest, plus `dockerspawner`, `jupyter-collaboration` and `plotly` from PyPI. The `databrix-submit` extension
is built in a throwaway stage with conda-forge `nodejs` 22, `@jupyterlab/builder` 4 and `hatchling` 1.27.0.
Local mail capture and these sandbox images never ship in Databrix images.

## Retained course datasets

`setup_demo_materials` copies the Plotly Express guide and the Ringvorlesung City-Car and Daimler Truck
projects from `legacy/data` into private demo-course buckets (enrolled users only; solutions staff-only until a team's final hand-in).
Their ownership and licence terms are **unrecorded**. The Daimler Truck tables (e.g. `vedoc_asa.csv`) look
like partner data. Confirm the rights holder and permitted use before production import or external showing.
