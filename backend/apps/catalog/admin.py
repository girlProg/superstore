from typing import TYPE_CHECKING, ClassVar

from django.contrib import admin

from apps.catalog.models import Category, Group, Product, ProductPhoto

if TYPE_CHECKING:
    from django.db.models import QuerySet
    from django.http import HttpRequest


class StockLevelFilter(admin.SimpleListFilter):
    """Narrow by stock level: none left, or some.

    The stock level is a count, so Django's own filter would offer one choice
    for every number in use.
    """

    title = "stock level"
    parameter_name = "stock_level"

    def lookups(self, *_args: object) -> list[tuple[str, str]]:
        return [("none", "None (0)"), ("some", "1 or more")]

    def queryset(self, _request: HttpRequest, queryset: QuerySet[Product]) -> QuerySet[Product]:
        match self.value():
            case "none":
                return queryset.filter(stock_level=0)
            case "some":
                return queryset.filter(stock_level__gt=0)
            case _:
                return queryset


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin[Category]):
    list_display = ("name", "position")
    list_editable = ("position",)
    search_fields = ("name",)
    fields = ("name", "photo", "position")


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin[Group]):
    list_display = ("name", "category")
    list_filter = ("category",)
    list_select_related = ("category",)
    search_fields = ("name",)
    autocomplete_fields = ("category",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin[Product]):
    list_display = ("name", "size", "category", "group", "price", "stock_level")
    list_editable = ("price", "stock_level")
    list_filter: ClassVar = ["category", "group", StockLevelFilter]
    list_select_related = ("category", "group")
    search_fields = ("name",)
    autocomplete_fields = ("category", "group")
    readonly_fields = ("created_at", "updated_at")
    fields = (
        "name",
        "size",
        "price",
        "photo",
        "category",
        "group",
        "stock_level",
        "cut_price",
        "cut_starts",
        "cut_ends",
        "created_at",
        "updated_at",
    )


@admin.register(ProductPhoto)
class ProductPhotoAdmin(admin.ModelAdmin[ProductPhoto]):
    """An extra photo for a product, beyond its main one (FR-17)."""

    list_display = ("product", "position")
    list_editable = ("position",)
    list_select_related = ("product",)
    autocomplete_fields = ("product",)
