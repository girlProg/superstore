# Deployment

Staging runs on [Openship](https://openship.io), a self-hosted platform on the owner's server, as the project `superstore-staging` at https://superstore-staging.yedite.ch. Every merge to `main` deploys it. Production is a separate project, added when the release pipeline (workflow ADR 0003) and the first customer screens exist.

| File | Holds |
|---|---|
| `openship.json` | Points Openship at `compose.openship.yml` |
| `compose.openship.yml` | The stack: `db`, `redis`, `api`, `worker` and `web` |
| `deploy/backend.Dockerfile` | The API and the Celery worker |
| `deploy/web.Dockerfile` | The one public container: Caddy with the built app and Django's static files |
| `deploy/Caddyfile` | Serves the app and static files, and passes `/api/`, `/healthz/` and the admin to the API |

Product photos are kept in Oracle Object Storage (ADR 0003), not on the server. Mail goes out through Oracle Email Delivery over SMTP from `noreply@superstore-staging.yedite.ch`, signed in as the shared `yeditech-mailer` user that sends for every Yeditech app. For now the only mail is an alert to the owner when the server hits an error.

## The project environment

Openship injects these into every container. Mark the secrets as secret. Values written in `compose.openship.yml` override them, so none of these appear there.

| Key | Value |
|---|---|
| `DJANGO_SECRET_KEY` | secret: a fresh random key |
| `DJANGO_ALLOWED_HOSTS` | `superstore-staging.yedite.ch,localhost` (the health check calls `localhost`) |
| `DJANGO_ADMIN_PATH` | the admin's path, ending in `/`; Caddy reads it too |
| `POSTGRES_PASSWORD` | secret: the database password |
| `DATABASE_URL` | secret: `postgres://superstore:<the same password>@db:5432/superstore` |
| `OBJECT_STORAGE_BUCKET` | the bucket's name |
| `OBJECT_STORAGE_ENDPOINT` | `https://<namespace>.compat.objectstorage.<region>.oraclecloud.com` |
| `OBJECT_STORAGE_REGION` | the bucket's region, such as `me-jeddah-1` |
| `OBJECT_STORAGE_ACCESS_KEY` | secret: the customer secret key's access key |
| `OBJECT_STORAGE_SECRET_KEY` | secret: the customer secret key itself |
| `OBJECT_STORAGE_PUBLIC_DOMAIN` | `objectstorage.<region>.oraclecloud.com/n/<namespace>/b/<bucket>/o` |
| `EMAIL_HOST` | `smtp.email.<region>.oci.oraclecloud.com` |
| `EMAIL_PORT` | `587` |
| `EMAIL_HOST_USER` | secret: the SMTP credential's username |
| `EMAIL_HOST_PASSWORD` | secret: the SMTP credential's password |
| `EMAIL_FROM` | an approved sender on a verified email domain |
| `DJANGO_ADMINS` | who is emailed about server errors, comma-separated |

`POSTGRES_PASSWORD` and the password inside `DATABASE_URL` must be the same; set both in one command. A changed value reaches the containers only on the next deploy.

## Things that are easy to break

- Keep both Dockerfiles free of BuildKit-only syntax (`# syntax=`, `RUN --mount`, heredocs). With it, Openship takes a build path that hangs when several services build from one context.
- The edge is the only way in, which is why `SECURE_PROXY_SSL_HEADER` trusts its header. Never publish the API's port 8000.
- `/healthz/` is exempt from the HTTPS redirect because the container health check calls it over plain HTTP.
- The bucket is public for reading. Anything private never goes in it; it gets a bucket of its own.
