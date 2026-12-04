# Docker images: build, run locally, deploy

Run every command from the repository root. Start Docker Desktop first (macOS: `open -a Docker`).
For the one-command demo setup see the [root README](../../README.md); this guide explains what happens underneath.

## Two images, seven services

| Image | Dockerfile | Services using it | Port |
| --- | --- | --- | --- |
| `backend` | [backend.Dockerfile](../../deploy/backend.Dockerfile) | `backend` (Gunicorn), `worker` (Celery), `dispatcher` | 8000 |
| `web` | [web.Dockerfile](../../deploy/web.Dockerfile) | `web` (Next.js standalone server) | 3000 |

The same backend image runs three processes; Compose only changes `command:`.
Notebooks are not part of this stack; a separate local DHBW stand-in is in the [notebook sandbox](notebook-sandbox.md).
`postgres`, `redis`, `proxy` (nginx) and local `storage` (MinIO) use public images.
Browsers only talk to `proxy` on port 8080, which sends `/api`, `/auth`, `/admin`, `/static`, `/healthz` to Django
and everything else to Next.js ([nginx.conf](../../deploy/nginx.conf)). Next.js itself calls Django at `BACKEND_URL`.

Both Dockerfiles are multi-stage: a `builder` stage installs frozen dependencies, a slim `runtime` stage
copies only the result and runs as UID 10001. The backend also has a `test` stage that runs the Django suite.

## Build the images

```bash
docker compose build backend web
docker build -f deploy/backend.Dockerfile --target test -t databrix/backend:test .
docker run --rm databrix/backend:test
docker image ls 'databrix/*'
```

The build context is the repository root; `.dockerignore` keeps `.env`, `legacy/`, data and `node_modules` out.

## Run the full stack locally with Compose

```bash
cp .env.example .env                              # only if .env does not exist yet
docker compose --profile local up -d --wait postgres redis storage
docker compose run --rm backend python manage.py migrate --noinput
docker compose run --rm backend python manage.py bootstrap_storage
docker compose run --rm backend python manage.py setup_dev_data     # demo accounts, development only
docker compose run --rm backend python manage.py setup_dev_media    # synthetic video/notebook
docker compose run --rm -v "$PWD/legacy/data:/legacy-data:ro" -e LEGACY_DATA_ROOT=/legacy-data \
  backend python manage.py setup_demo_materials                     # optional: real course notebooks/data
docker compose --profile local up -d --wait
```

Open <http://localhost:8080/en/login>; the demo password is `DEMO_PASSWORD` from `.env`.
`--profile local` adds MinIO; without it Compose expects external S3. `--wait` blocks until health checks pass.
Migrations run as one-off containers (`run --rm`), never in every replica's start command.
`legacy/` is not in any image; `-v ...:ro` mounts it read-only for that single command only.

## Everyday Compose commands

| Goal | Command |
| --- | --- |
| Status and health | `docker compose ps` |
| Follow logs | `docker compose logs -f --tail=100 web backend worker` |
| Shell in a running container | `docker compose exec backend sh` |
| Django management command | `docker compose exec backend python manage.py <command>` |
| Rebuild after code changes | `docker compose build backend web && docker compose --profile local up -d --wait` |
| Stop, keep data | `docker compose --profile local stop` or `down` |
| Delete all local data | `docker compose --profile local down -v` (irreversible) |
| Inspect merged configuration | `docker compose config` |

## Run a single image without Compose

Useful for learning or debugging one container. Images are read-only, so give them a writable `/tmp`.

```bash
docker network create databrix-solo
docker run -d --name solo-backend --network databrix-solo -p 8000:8000 --read-only --tmpfs /tmp \
  -e DATABASE_URL=sqlite:////tmp/solo.sqlite3 -e ALLOWED_HOSTS=localhost,solo-backend \
  databrix/backend:local                            # throwaway SQLite in tmpfs, development settings
docker exec solo-backend python manage.py migrate --noinput
curl -s http://localhost:8000/healthz/
docker run -d --name solo-web --network databrix-solo -p 3000:3000 --read-only --tmpfs /tmp \
  -e BACKEND_URL=http://solo-backend:8000 -e PUBLIC_ORIGIN=http://localhost:3000 databrix/web:local
open http://localhost:3000/en/login                 # macOS; otherwise open the URL in a browser
docker rm -f solo-web solo-backend && docker network rm databrix-solo
```

Without PostgreSQL, Redis and object storage, login and pages work only partially; uploads and email need the full stack.
Inspect a container with `docker logs -f solo-backend`, `docker inspect --format '{{.State.Health.Status}}' solo-backend`.

## Deploy prebuilt images to a server

1. Publish: push a tag such as `v1.0.0`; [images.yml](../../.github/workflows/images.yml) builds both runtime images
   and pushes `ghcr.io/<owner>/databrix/backend` and `.../web`. Pull requests only build.
2. Prepare the host: Docker Engine 24+, Compose 2.24.4+, a checkout of the same tag (for Compose files and nginx.conf).
3. Configure: `cp deploy/production.env.example .env && chmod 600 .env`; replace every `CHANGE` value.
   Set `DATABRIX_VERSION` to the released tag; never deploy `latest`.
4. Log in if the package is private: `docker login ghcr.io` with a read-only package token.
5. Pull and prepare (alias for brevity):

```bash
alias dc='docker compose -f compose.yaml -f compose.production.yaml'
dc pull
dc up -d --wait postgres redis
dc run --rm backend python manage.py check --deploy
dc run --rm backend python manage.py migrate --noinput
dc run --rm backend python manage.py bootstrap_storage
dc up -d --wait
dc exec backend python manage.py createsuperuser    # first deployment only
```

With managed PostgreSQL/Redis add `-f compose.external.yaml` and skip `up postgres redis`.
The proxy listens on `127.0.0.1:8080`; put a TLS ingress in front of it ([deployment guide](deployment.md)).
Django refuses to start in production with local secrets, HTTP origins, console email or non-HTTPS storage;
read `dc logs backend` if a container restarts. Running `docker compose config` on the server shows resolved values.

## Upgrade and rollback

```bash
# edit DATABRIX_VERSION in .env, then:
dc pull && dc run --rm backend python manage.py migrate --noinput && dc up -d --wait
```

Back up PostgreSQL before migrating ([recovery](recovery.md)). Rolling back means setting the previous
`DATABRIX_VERSION` and `dc up -d --wait`, which is only safe when no new migration has run; follow [rollout](rollout.md).

## Troubleshooting

| Symptom | Check |
| --- | --- |
| `Cannot connect to the Docker daemon` | Start Docker Desktop and wait for the engine |
| `required variable DATABRIX_VERSION is missing` | `.env` lacks the production image settings |
| Container `unhealthy` | `docker compose logs <service>`; backend health is `/healthz/` |
| `DisallowedHost` / HTTP 400 | Add the public host and `localhost` to `ALLOWED_HOSTS` |
| Port 8080 in use | Set `HTTP_PORT` in `.env` or stop the other listener |

More cases are in [troubleshooting](troubleshooting.md). Local runs never prove production or provider readiness.
