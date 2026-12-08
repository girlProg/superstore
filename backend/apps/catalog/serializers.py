from typing import ClassVar

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.models import Category, Product
from apps.pictures import small_copy_url


class CategorySerializer(serializers.ModelSerializer[Category]):
    class Meta:
        model = Category
        fields = ("id", "name")


class ProductSerializer(serializers.ModelSerializer[Product]):
    """A product as anyone may see it: whether it is out of stock, never how many there are.

    The view gives `photo_edge`, the size of photo its screen needs.
    """

    category = serializers.UUIDField(source="category_id", read_only=True)
    photo = serializers.SerializerMethodField()
    out_of_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields: ClassVar = ["id", "name", "size", "price", "photo", "category", "out_of_stock"]

    @extend_schema_field({"type": "string", "nullable": True})
    def get_photo(self, product: Product) -> str | None:
        return small_copy_url(product.photo, self.context["photo_edge"])


class ProductDetailSerializer(ProductSerializer):
    """A product's own page: every photo it has, the main one first (FR-17)."""

    photos = serializers.SerializerMethodField()

    class Meta(ProductSerializer.Meta):
        fields: ClassVar = [*ProductSerializer.Meta.fields, "photos"]

    @extend_schema_field({"type": "array", "items": {"type": "string"}})
    def get_photos(self, product: Product) -> list[str]:
        edge = self.context["photo_edge"]
        urls = [small_copy_url(product.photo, edge)]
        urls += [small_copy_url(extra.photo, edge) for extra in product.extra_photos.all()]
        return [url for url in urls if url is not None]


class ShelfQuerySerializer(serializers.Serializer[None]):
    category = serializers.UUIDField(required=False)
    search = serializers.CharField(required=False, allow_blank=True)
