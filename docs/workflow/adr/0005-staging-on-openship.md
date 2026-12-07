# 0005 Staging runs on Openship first; production comes later

Status: accepted, 7 Dec 2026

Staging is an Openship project on the owner's server, at superstore-staging.yedite.ch, and every merge to `main` deploys it. One public container runs Caddy, built in stages so it carries the built app and Django's static files, and passes the API, the health check and the admin to Django. A Celery worker runs from the start; the scheduler does not run until a ticket adds a scheduled job.

Rejected: putting production up at the same time, before the release pipeline in 0003 and any customer screen exist. WhiteNoise for the static files, which adds a package and still leaves the app needing a container of its own.

Consequences: production is a second Openship project, added with the release pipeline. Until then nothing customer-facing is live.
