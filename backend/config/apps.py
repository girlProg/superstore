from django.contrib.admin.apps import AdminConfig as DjangoAdminConfig
from django.core import checks

from config.checks import admin_path_is_not_the_default


class AdminConfig(DjangoAdminConfig):
    default_site = "config.admin.SuperuserAdminSite"

    def ready(self) -> None:
        super().ready()
        checks.register(checks.Tags.security)(admin_path_is_not_the_default)
