import uuid
from decimal import Decimal
from typing import ClassVar

from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower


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
