from typing import ClassVar

from django.db.models.functions import Lower
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.models import Category, Group, Product
from apps.pictures import small_copy_url


class CategorySerializer(serializers.ModelSerializer[Category]):
    class Meta:
        model = Category
        fields = ("id", "name")


class GroupSerializer(serializers.ModelSerializer[Group]):
    """A category's own group, and as staff change it (FR-18's dashboard section)."""

    class Meta:
        model = Group
        fields = ("id", "name")

    def validate_name(self, name: str) -> str:
        category_id = (
            self.instance.category_id if self.instance is not None else self.context["category_id"]
        )
        existing = Group.objects.annotate(lower_name=Lower("name")).filter(
            category_id=category_id, lower_name=name.lower()
        )
        if self.instance is not None:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            message = "A group with this name already exists in this category."
            raise serializers.ValidationError(message)
        return name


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
