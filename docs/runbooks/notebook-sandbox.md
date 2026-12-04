# Local notebook sandbox (DHBW stand-in)

Databrix never runs notebooks. [deploy/notebook-sandbox](../../deploy/notebook-sandbox/compose.yaml) runs a separate
JupyterHub that plays DHBW's role, so the guided course start, embedded lab and hand-in can be rehearsed locally.

## What students experience

1. Course page: title and description with the next steps (left); the course card (right) holds the intro video,
   the facts and "what you'll learn". Steps: intro video → *alone or in a team* → notebook below. The lab unlocks
   only after ~90 % of the video actually played. Lessons are not listed on the course page.
2. *Notebook starten* opens JupyterLab **inside the course page** (new-tab button as fallback), directly in the
   exercise notebook. The workspace is flat and holds only the **current exercise's** notebooks, `.py` and data
   files (zip archives are unpacked); no lesson folders, videos or images.
3. JupyterLab runs in the simple single-document mode without sidebars. The blue **Abgeben** button at the top
   right of the notebook toolbar hands the saved notebook in. Handing in is final; the student then compares
   their notebook cell by cell with the model solution on the submission page. The next launch adds the next
   exercise (a clashing name gets the exercise title, e.g. `starter (Daimler Truck).ipynb`).

## How it works

| Step | Databrix | Hub ([plugin](../../deploy/notebook-sandbox/databrix_hub/__init__.py)) |
| --- | --- | --- |
| Gate | `launch()`: enrolled, intro watched (`intro`), team or alone chosen (`choose`), HTTPS/host | — |
| Launch | Signs a 120 s single-use token (+ a 12 h submit token for this person and team) | Verifies, logs in, grants one workspace |
| Files | `/api/v1/notebook-hub/materials/`: current exercise only, flat, `open` flag | Caches, copies, runs `databrix-sync`, opens the notebook |
| Hand in | `/api/v1/notebook-hub/submissions/`: same checks as an upload, then validation | `databrix-submit` extension forwards the saved file |

"Alone" is a closed one-person team (own workspace, own submissions); it can be changed until the first accepted
submission. Databrix never writes into or reads workspaces. The Hub mounts the Docker socket: **sandbox only**.

## 1. Keys and hosts (once)

```bash
bash scripts/notebook-keys.sh   # private key into .env, public key into deploy/notebook-sandbox/.env, never printed
```

`.env` also needs `NOTEBOOK_ALLOWED_HOSTS=jupyter.localhost` (only for the direct https address).

## 2. Start both stacks

```bash
docker compose --profile local up -d --wait
docker compose -f deploy/notebook-sandbox/compose.yaml up -d --build --wait
docker compose run --rm backend python manage.py setup_dev_media   # details, intro video, cover, lab URL
```

The demo courses use `http://localhost:8080/jupyterhub/`: nginx serves the sandbox Hub under the Databrix origin
([local route](../../deploy/nginx-local.d/jupyterhub.conf), absent in production), so the embedded lab needs no
third-party cookies. The Hub allows framing only by `DATABRIX_FRAME_ANCESTORS` (`'self' http://localhost:8080`).

## 3. Instructor settings

*Verwalten* tab of a course: summary, learning outcomes (one per line), duration, time commitment, pace, lab URL;
upload the intro video and cover image under *Kursvideo und -bild*, select them, save. Notebook access needs no
per-student confirmation with signed launches; *Benutzer* can block a single student (✓ → —).

## 4. Check it

1. New student: join *Data Science Foundations*, watch the video, choose *Allein arbeiten*, *Notebook starten*:
   the frame shows only the Plotly guide notebook.
2. *Abgeben* → confirm → *Mit Musterlösung vergleichen* → changed cells are marked Δ. A second hand-in is refused.
3. *Data Science* with `student` + `student2` (team 1): same workspace, live co-editing; `student3` gets 403 there.

Automated: `LAB_E2E=1 pnpm test:e2e -- lab` (this whole flow in a real browser).
Plugin tests: `uv run --no-project --with jupyterhub==5.5.5 --with "pyjwt[crypto]==2.15.1" --with pytest pytest deploy/notebook-sandbox/tests -q`.

## Operating the sandbox

| Goal | Command (from repository root) |
| --- | --- |
| Logs | `docker compose -f deploy/notebook-sandbox/compose.yaml logs -f hub` |
| Restart workspaces (new image/settings) | `docker ps -q --filter name=jupyter- \| xargs docker stop` (files stay) |
| Start workspaces from scratch (**deletes student files**) | stop them, then `docker volume ls -q --filter name=databrix-workspace \| xargs docker volume rm` |
| Reset Hub state | `docker compose -f deploy/notebook-sandbox/compose.yaml down -v` (workspace volumes stay) |

Workspaces created before 2026-11-24 still contain the old lesson folders (sync never deletes); only removing their
volume clears them.

## What this does and does not prove

Locally verified 2026-11-24: guided start, embedded lab, flat current-exercise workspace, hand-in from JupyterLab,
finality, solution comparison, isolation. Not proven: DHBW running the plugin and extension, same-site HTTPS hosting
for the embedded lab, resource limits, backups. See the [handoff](../handoff/current-state.md).
