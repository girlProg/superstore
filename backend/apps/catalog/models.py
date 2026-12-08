import uuid
from decimal import Decimal
from typing import ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower

# A product's main photo plus this many extra ones (FR-17).
MAX_EXTRA_PHOTOS = 7


class Category(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    name = models.CharField(max_length=100)
    photo = models.ImageField(upload_to="categories/", blank=True)
    position = models.PositiveIntegerField(
        default=0, help_text="Staff set the order categories show in. Lower shows first."
    )

    class Meta:
        ordering = ("position", "name")
        verbose_name_plural = "categories"
        constraints: ClassVar = [
            models.UniqueConstraint(
                Lower("name"),
                name="catalog_category_name_unique",
                violation_error_message="A category with this name already exists.",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    name = models.CharField(max_length=200)
    size = models.CharField(max_length=50, blank=True)
    price = models.DecimalField(
        "price (₦)",
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    photo = models.ImageField(upload_to="products/", blank=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    stock_level = models.PositiveIntegerField(default=0, help_text="How many are on the shelf.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name", "size")
        constraints: ClassVar = [
            models.UniqueConstraint(
                Lower("name"),
                Lower("size"),
                name="catalog_product_name_size_unique",
                violation_error_message="A product with this name and size already exists.",
            ),
            # The validator above words the error on the field; this holds for
            # writes that skip validation.
            models.CheckConstraint(
                condition=models.Q(price__gt=0), name="catalog_product_price_above_zero"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name}, {self.size}" if self.size else self.name


class ProductPhoto(models.Model):
    """An extra photo for a product, beyond its main one (FR-17).

    Staff set the order these show in, after the main photo.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="extra_photos")
    photo = models.ImageField(upload_to="products/")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ("position",)
        constraints: ClassVar = [
            models.UniqueConstraint(
                "product",
                "position",
                name="catalog_productphoto_product_position_unique",
                violation_error_message="Two extra photos of one product cannot share an order.",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.product}, extra photo {self.position}"

    def clean(self) -> None:
        super().clean()
        if self.product_id is None:
            return
        siblings = ProductPhoto.objects.filter(product_id=self.product_id).exclude(pk=self.pk)
        if siblings.count() >= MAX_EXTRA_PHOTOS:
            message = f"A product may have at most {MAX_EXTRA_PHOTOS} extra photos."
            raise ValidationError(message)
