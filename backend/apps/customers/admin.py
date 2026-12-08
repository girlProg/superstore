from django.contrib import admin

from apps.customers.models import Address, Customer


class AddressInline(admin.TabularInline[Address, Customer]):
    model = Address
    extra = 0
    readonly_fields = ("created_at", "updated_at")


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin[Customer]):
    list_display = ("__str__", "email", "phone", "created_at")
    search_fields = ("email", "phone")
    readonly_fields = ("created_at", "updated_at")
    inlines = (AddressInline,)
