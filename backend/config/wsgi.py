import os

from django.core.wsgi import get_wsgi_application

# As in config/celery.py: no settings module named means production.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")

application = get_wsgi_application()
