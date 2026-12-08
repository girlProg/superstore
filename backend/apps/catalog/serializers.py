from typing import Any, ClassVar

from django.db.models.functions import Lower
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.models import Category, Product
from apps.pictures import small_copy_url


class CategoryPictureField(serializers.ImageField):
    """Written as the uploaded file; read as the small round copy."""

    @extend_schema_field({"type": "string", "nullable": True})
    def to_representation(self, value: Any) -> str | None:  # noqa: ANN401
        return small_copy_url(value, self.context["photo_edge"])


class CategorySerializer(serializers.ModelSerializer[Category]):
    """A category as anyone may see it, and as staff change it (FR-13).

    The view gives `photo_edge` for the round photo.
    """

    photo = CategoryPictureField(required=False)

    class Meta:
        model = Category
        fields: ClassVar = ["id", "name", "photo", "position"]

    def validate_name(self, name: str) -> str:
        existing = Category.objects.annotate(lower_name=Lower("name")).filter(
            lower_name=name.lower()
        )
        if self.instance is not None:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            message = "A category with this name already exists."
            raise serializers.ValidationError(message)
        return name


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


class ShelfQuerySerializer(serializers.Serializer[None]):
    category = serializers.UUIDField(required=False)
    search = serializers.CharField(required=False, allow_blank=True)
