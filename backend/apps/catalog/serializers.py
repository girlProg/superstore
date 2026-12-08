from typing import ClassVar

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.models import Category, Group, Product
from apps.pictures import small_copy_url


class CategorySerializer(serializers.ModelSerializer[Category]):
    class Meta:
        model = Category
        fields = ("id", "name")


class GroupSerializer(serializers.ModelSerializer[Group]):
    category = serializers.UUIDField(source="category_id", read_only=True)

    class Meta:
        model = Group
        fields = ("id", "name", "category")


class ProductSerializer(serializers.ModelSerializer[Product]):
    """A product as anyone may see it: whether it is out of stock, never how many there are.

    The view gives `photo_edge`, the size of photo its screen needs.
    """

    category = serializers.UUIDField(source="category_id", read_only=True)
    group = serializers.UUIDField(source="group_id", read_only=True, allow_null=True)
    photo = serializers.SerializerMethodField()
    out_of_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields: ClassVar = [
            "id",
            "name",
            "size",
            "price",
            "photo",
            "category",
            "group",
            "out_of_stock",
        ]

    @extend_schema_field({"type": "string", "nullable": True})
    def get_photo(self, product: Product) -> str | None:
        return small_copy_url(product.photo, self.context["photo_edge"])


class ShelfQuerySerializer(serializers.Serializer[None]):
    category = serializers.UUIDField(required=False)
    search = serializers.CharField(required=False, allow_blank=True)
