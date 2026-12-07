.PHONY: check tools-check backend-check up down migrate run web worker \
	tools-lint tools-types tools-test map \
	backend-lint backend-types backend-migrations backend-deploy-check backend-test \
	api-types api-types-check frontend-check frontend-install frontend-lint frontend-format frontend-types frontend-test frontend-build \
	browser-check browser-install browser-test

# The port Django listens on with `make run`.
PORT ?= 8050

# Long enough to pass Django's own check on the key. Used for nothing else.
DEPLOY_CHECK_KEY := deploy-check-only-never-a-real-key-0123456789-abcdefghij

# The production settings read where photos are kept. The check connects to none of it.
DEPLOY_CHECK_STORAGE := OBJECT_STORAGE_BUCKET=unused OBJECT_STORAGE_ENDPOINT=https://unused.invalid \
	OBJECT_STORAGE_REGION=unused OBJECT_STORAGE_ACCESS_KEY=unused OBJECT_STORAGE_SECRET_KEY=unused \
	OBJECT_STORAGE_PUBLIC_DOMAIN=unused.invalid EMAIL_HOST=unused.invalid EMAIL_PORT=587 \
	EMAIL_HOST_USER=unused EMAIL_HOST_PASSWORD=unused EMAIL_FROM=unused@unused.invalid \
	DJANGO_ADMINS=unused@unused.invalid

check: tools-check backend-check frontend-check api-types-check browser-check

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
	cd backend && DJANGO_SECRET_KEY=$(DEPLOY_CHECK_KEY) $(DEPLOY_CHECK_STORAGE) uv run python manage.py check --deploy --fail-level WARNING --settings=config.settings.production

# The tests that drive a browser run in `make browser-test` instead.
backend-test:
	cd backend && uv run pytest apps config ../tests -m "not browser"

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

# ---- Browser tests: a real browser taps through the shop at phone width ----
# Needs what the backend and the frontend need. Builds the shop, then runs every test
# under tests/ that drives a browser.

browser-check: frontend-install frontend-build browser-install browser-test

# Downloads the browser the first time; after that it finds it and does nothing.
browser-install:
	cd backend && uv run playwright install chromium

# Runs against the shop as `make frontend-build` last built it. A failing test leaves a
# screenshot and a trace in backend/test-results/. pytest finds the backend's settings
# through the paths it is given, and ../tests alone leads to none, so -c names them.
browser-test:
	cd backend && uv run pytest -c pyproject.toml ../tests -m browser --no-cov \
		--screenshot only-on-failure --tracing retain-on-failure

# ---- API types: the frontend's types are generated from the backend's schema ----

API_TYPES := frontend/src/api/schema.d.ts
# Inside frontend/node_modules, which git ignores and `npm ci` replaces.
API_SCHEMA := frontend/node_modules/.tmp/schema.yaml

# Writes the backend's OpenAPI schema, then the TypeScript types made from it.
api-types:
	mkdir -p frontend/node_modules/.tmp
	cd backend && uv run python manage.py spectacular --settings=config.settings.test --file ../$(API_SCHEMA)
	cd frontend && npx openapi-typescript ../$(API_SCHEMA) --output ../$(API_TYPES) && npx prettier --write ../$(API_TYPES)

# Fails when the committed types no longer match the backend. Run `make api-types` to fix.
api-types-check: api-types
	git diff --exit-code -- $(API_TYPES)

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
