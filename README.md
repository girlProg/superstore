# Superstore

An ordering app for one supermarket, in the style of a food-delivery app: customers browse the store's products, fill a basket and order for delivery. It is one mobile-first web app.

## What is here

| Path | Holds |
|---|---|
| `board/features.yaml` | The feature map: every ticket, its requirement, its risk level and whether it is ready to build |
| `backend/` | The Django project: the API, the admin and background jobs |
| `frontend/` | The React app |
| `compose.yml` | Postgres 18 and Redis for a developer's machine |
| `docs/adr/` | Decisions about the system, each with its reason |
| `docs/workflow/adr/` | Decisions about how the system is built |
| `tools/` | Repository tooling: the feature-map validator and the path rules |
| `.github/workflows/` | The checks that run on every pull request and on `main` |

## Running it

It needs [uv](https://docs.astral.sh/uv/), Node 26 (`frontend/.nvmrc`) and Docker. Django and Vite run directly on your machine; only Postgres and Redis run in Docker.

```sh
cp backend/.env.example backend/.env
make up        # start Postgres and Redis
make migrate
make run       # the backend, http://localhost:8050
make web       # the frontend's dev server
```

| Address | Serves |
|---|---|
| `/healthz/` | Whether the database and Redis answer |
| `/api/v1/docs/` | The API documentation, for superusers |
| The value of `DJANGO_ADMIN_PATH` | Django's admin, for superusers |

`make worker` starts the background-job worker. `make down` stops Postgres and Redis.

## Checks

```sh
make check
```

This runs the linter, the type checker and the tests for the tools, the backend and the frontend, the feature-map validator, a check that every model change has a migration, Django's deployment check against the production settings, and the frontend build. The backend's tests need `make up` first.

## Tickets and roles

Work is tracked as tickets in `board/features.yaml`. A ticket is built only once its `status` is `ready`.

A pull request belongs to one role, named in its branch (`build-FR-07`), and may change only that role's files. `tools/src/superstore_tools/path_rules.py` defines the areas.

| Role | May change |
|---|---|
| `spec` | `tests/acceptance/`, `tests/rules/` |
| `build` | `backend/`, `frontend/` |
| `challenge` | `tests/challenge/`, by adding files only |
| `ticket` | `board/features.yaml` |

The pipeline, the tools and the deployment files are changed by the repository owner only.
