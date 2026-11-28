# 0002 A hand-built Django project

Status: accepted, 28 Nov 2026

The backend starts as a plain Django project with the settings split into base, local, test and production (`config/settings/`). A package is added only when a ticket needs it.

Rejected: generating the project from cookiecutter-django. It brings allauth, crispy forms, Mailpit, Sphinx and Traefik before any of them is needed.

Consequences: the hardening that the template gives for free is written here and checked by `manage.py check --deploy`.
