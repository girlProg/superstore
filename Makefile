.PHONY: check tools-check backend-check up down migrate run web worker \
	tools-lint tools-types tools-test map \
	backend-lint backend-types backend-migrations backend-deploy-check backend-test \
	frontend-check frontend-install frontend-lint frontend-format frontend-types frontend-test frontend-build

# The port Django listens on with `make run`.
PORT ?= 8050

# Long enough to pass Django's own check on the key. Used for nothing else.
DEPLOY_CHECK_KEY := deploy-check-only-never-a-real-key-0123456789-abcdefghij

check: tools-check backend-check frontend-check

# ---- Tools and feature map ----

tools-check: tools-lint tools-types tools-test map

tools-lint:
	cd tools && uv run ruff check . && uv run ruff format --check .

tools-types:
	cd tools && uv run mypy

tools-test:
	cd tools && uv run pytest

map:
	cd tools && uv run superstore-tools validate-map ../board/features.yaml

# ---- Backend: needs Postgres and Redis (`make up`) and backend/.env ----

backend-check: backend-lint backend-types backend-migrations backend-deploy-check backend-test

backend-lint:
	cd backend && uv run ruff check . && uv run ruff format --check .

backend-types:
	cd backend && uv run mypy

# Fails when a model has changed and no migration was written for it.
backend-migrations:
	cd backend && uv run python manage.py makemigrations --check --dry-run --settings=config.settings.test

# Loads the production settings and fails on any of Django's deployment warnings.
backend-deploy-check:
	cd backend && DJANGO_SECRET_KEY=$(DEPLOY_CHECK_KEY) uv run python manage.py check --deploy --fail-level WARNING --settings=config.settings.production

backend-test:
	cd backend && uv run pytest

# ---- Frontend: needs Node 26 (frontend/.nvmrc) ----

frontend-check: frontend-install frontend-lint frontend-format frontend-types frontend-test frontend-build

# Installs exactly what package-lock.json lists, with the rules in frontend/.npmrc.
frontend-install:
	cd frontend && npm ci

frontend-lint:
	cd frontend && npm run lint

frontend-format:
	cd frontend && npm run format

frontend-types:
	cd frontend && npm run types

frontend-test:
	cd frontend && npm test

frontend-build:
	cd frontend && npm run build

# ---- Running it on your machine ----

up:
	docker compose up --detach --wait

down:
	docker compose down

migrate:
	cd backend && uv run python manage.py migrate

run:
	cd backend && uv run python manage.py runserver $(PORT)

web:
	cd frontend && npm run dev

worker:
	cd backend && DJANGO_SETTINGS_MODULE=config.settings.local uv run celery --app config worker --loglevel info
