# The one public container: Caddy serving the built app and Django's static files, and
# passing the API, the health check and the admin to the backend. Built in stages so every
# deploy ships static files and an app that match the code it deploys.
# No BuildKit-only syntax: see backend.Dockerfile.

FROM python:3.14-slim AS static

ENV PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/usr/local \
    UV_LINK_MODE=copy

COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv

WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./

# The production settings must load to collect the files; nothing here is connected to.
RUN DJANGO_SETTINGS_MODULE=config.settings.production \
    DJANGO_SECRET_KEY=build-only-never-a-real-key-0123456789-abcdefghijklmnop \
    DJANGO_ALLOWED_HOSTS=localhost \
    DJANGO_ADMIN_PATH=unused/ \
    DATABASE_URL=postgres://unused:unused@localhost:5432/unused \
    REDIS_URL=redis://localhost:6379/0 \
    OBJECT_STORAGE_BUCKET=unused \
    OBJECT_STORAGE_ENDPOINT=https://unused.invalid \
    OBJECT_STORAGE_REGION=unused \
    OBJECT_STORAGE_ACCESS_KEY=unused \
    OBJECT_STORAGE_SECRET_KEY=unused \
    OBJECT_STORAGE_PUBLIC_DOMAIN=unused.invalid \
    EMAIL_HOST=unused.invalid \
    EMAIL_PORT=587 \
    EMAIL_HOST_USER=unused \
    EMAIL_HOST_PASSWORD=unused \
    EMAIL_FROM=unused@unused.invalid \
    DJANGO_ADMINS=unused@unused.invalid \
    python manage.py collectstatic --noinput


FROM node:26-alpine AS app

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
RUN npm ci
COPY frontend/ ./
RUN npm run build


FROM caddy:2-alpine

COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=static /app/staticfiles /srv/static
COPY --from=app /app/dist /srv/www

EXPOSE 80
