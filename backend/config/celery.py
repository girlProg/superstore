import os

from celery import Celery

# A worker started without a settings module gets the production one, which
# refuses to start on a machine that lacks its settings.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")

app = Celery("superstore")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(name="config.ping")
def ping() -> str:
    return "pong"
