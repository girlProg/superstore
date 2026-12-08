from django.contrib import admin

from apps.store.models import Banner


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin[Banner]):
    list_display = ("words", "starts", "ends", "position")
    list_editable = ("position",)
