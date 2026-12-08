from typing import TYPE_CHECKING, Any, ClassVar

from django.db.models.functions import Lower
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.models import MAX_EXTRA_PHOTOS, Category, Group, Product, ProductPhoto
from apps.pictures import CARD_EDGE, small_copy_url

if TYPE_CHECKING:
    from django.core.files.base import File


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

    def to_representation(self, instance: Category) -> dict[str, Any]:
        shown = super().to_representation(instance)
        # Where a category sits is staff's to read; the public list stays id, name, photo.
        user = getattr(self.context.get("request"), "user", None)
        if user is None or not user.is_staff:
            shown.pop("position", None)
        return shown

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
    photos = serializers.SerializerMethodField()
    out_of_stock = serializers.BooleanField(read_only=True)
    cut_price = serializers.SerializerMethodField()
    percent_off = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields: ClassVar = [
            "id",
            "name",
            "size",
            "price",
            "photo",
            "photos",
            "category",
            "group",
            "out_of_stock",
            "cut_price",
            "percent_off",
        ]

    @extend_schema_field({"type": "string", "nullable": True})
    def get_photo(self, product: Product) -> str | None:
        return small_copy_url(product.photo, self.context["photo_edge"])

    @extend_schema_field({"type": "array", "items": {"type": "string"}})
    def get_photos(self, product: Product) -> list[str]:
        edge = self.context["photo_edge"]
        urls = [small_copy_url(product.photo, edge)]
        urls += [small_copy_url(extra.photo, edge) for extra in product.extra_photos.all()]
        return [url for url in urls if url is not None]

    @extend_schema_field({"type": "string", "nullable": True})
    def get_cut_price(self, product: Product) -> str | None:
        cut = product.active_cut()
        return str(cut[0]) if cut is not None else None

    @extend_schema_field({"type": "integer", "nullable": True})
    def get_percent_off(self, product: Product) -> int | None:
        cut = product.active_cut()
        return cut[1] if cut is not None else None


class ShelfQuerySerializer(serializers.Serializer[None]):
    category = serializers.UUIDField(required=False)
    search = serializers.CharField(required=False, allow_blank=True)


class ProductPhotoPictureField(serializers.ImageField):
    """Written as the uploaded file; read as the small copy's address."""

    @extend_schema_field({"type": "string", "nullable": True})
    def to_representation(self, value: File[Any]) -> str | None:
        return small_copy_url(value, CARD_EDGE)  # type: ignore[arg-type]


class ProductPhotoSerializer(serializers.ModelSerializer[ProductPhoto]):
    """An extra photo, for staff to add, reorder and delete on the product form (FR-17)."""

    photo = ProductPhotoPictureField()

    class Meta:
        model = ProductPhoto
        fields: ClassVar = ["id", "photo", "position"]
        read_only_fields: ClassVar = ["id", "position"]

    def create(self, validated_data: dict[str, Any]) -> ProductPhoto:
        product: Product = self.context["product"]
        position = product.extra_photos.count()
        if position >= MAX_EXTRA_PHOTOS:
            message = f"A product may have at most {MAX_EXTRA_PHOTOS} extra photos."
            raise serializers.ValidationError({"photo": message})
        return ProductPhoto.objects.create(product=product, position=position, **validated_data)


class ProductPhotoMoveSerializer(serializers.Serializer[None]):
    direction = serializers.ChoiceField(choices=("up", "down"))
