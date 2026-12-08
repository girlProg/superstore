import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

if TYPE_CHECKING:
    from datetime import date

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


class Group(models.Model):
    """A group inside one category, such as Eggs or Cheese inside Dairy and eggs (FR-18)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    name = models.CharField(max_length=100)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="groups")

    class Meta:
        ordering = ("name",)
        constraints: ClassVar = [
            models.UniqueConstraint(
                Lower("name"),
                "category",
                name="catalog_group_name_unique_in_category",
                violation_error_message="A group with this name already exists in this category.",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.category.name})"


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
    group = models.ForeignKey(
        Group,
        on_delete=models.PROTECT,
        related_name="products",
        null=True,
        blank=True,
        help_text="The group inside the category this product shows in, if any.",
    )
    stock_level = models.PositiveIntegerField(default=0, help_text="How many are on the shelf.")
    cut_price = models.DecimalField(
        "cut price (₦)",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal("0.01"))],
        help_text="The shelf price while the cut is within its dates. Always less than price.",
    )
    cut_starts = models.DateField(null=True, blank=True, verbose_name="cut starts")
    cut_ends = models.DateField(null=True, blank=True, verbose_name="cut ends")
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
            models.CheckConstraint(
                condition=models.Q(cut_price__isnull=True) | models.Q(cut_price__gt=0),
                name="catalog_product_cut_price_above_zero",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.name}, {self.size}" if self.size else self.name

    def clean(self) -> None:
        super().clean()
        if self.group is not None and self.group.category_id != self.category_id:
            message = "The group must be inside this product's own category."
            raise ValidationError({"group": message})
        cut_fields = (self.cut_price, self.cut_starts, self.cut_ends)
        if any(value is not None for value in cut_fields) and not all(
            value is not None for value in cut_fields
        ):
            message = "A price cut needs a cut price, a start date and an end date, all three."
            raise ValidationError(message)
        if self.cut_price is not None and self.price is not None and self.cut_price >= self.price:
            raise ValidationError({"cut_price": "The cut price must be less than the old price."})
        if (
            self.cut_starts is not None
            and self.cut_ends is not None
            and self.cut_starts > self.cut_ends
        ):
            raise ValidationError({"cut_ends": "The end date cannot be before the start date."})

    def active_cut(self, today: date | None = None) -> tuple[Decimal, int] | None:
        """Return the cut price and the whole-number percentage off, while the cut is current.

        None outside the cut's dates, or when the product has no cut at all.
        """
        if self.cut_price is None or self.cut_starts is None or self.cut_ends is None:
            return None
        today = today if today is not None else timezone.localdate()
        if not (self.cut_starts <= today <= self.cut_ends):
            return None
        percent_off = round((self.price - self.cut_price) / self.price * 100)
        return self.cut_price, percent_off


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
