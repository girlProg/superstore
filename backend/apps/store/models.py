import uuid
from typing import TYPE_CHECKING, ClassVar

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

if TYPE_CHECKING:
    from datetime import date

SIMILAR_PRODUCTS_MOST = 50

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


class HeaderColour(models.TextChoices):
    RED = "red"
    GREEN = "green"
    WHITE = "white"


class StoreSettings(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    # Always true and unique, so the database itself refuses a second row.
    only = models.BooleanField(default=True, unique=True, editable=False)
    name = models.CharField(max_length=100, blank=True)
    address = models.CharField(max_length=255, blank=True)
    logo = models.ImageField(upload_to="store/", blank=True)
    header_colour = models.CharField(
        max_length=5, choices=HeaderColour.choices, default=HeaderColour.RED
    )
    # {day: {"opens": "HH:MM", "closes": "HH:MM"}} for all of DAYS; null until staff set it.
    opening_hours = models.JSONField(null=True, blank=True)
    # Where a customer who pays by bank transfer sends the money. Blank until staff set it.
    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_name = models.CharField(max_length=100, blank=True)
    bank_account_number = models.CharField(max_length=20, blank=True)
    similar_products = models.PositiveSmallIntegerField(
        default=8,
        validators=[MinValueValidator(1), MaxValueValidator(SIMILAR_PRODUCTS_MOST)],
        help_text="How many products from the same category the product page shows.",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "store settings"
        constraints: ClassVar = [
            models.CheckConstraint(condition=models.Q(only=True), name="store_settings_only_one"),
        ]

    def __str__(self) -> str:
        return self.name or "Store settings"


class Banner(models.Model):
    """A promo banner on the home screen (FR-11), shown while today is within its dates."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    picture = models.ImageField(upload_to="banners/")
    words = models.CharField(max_length=200)
    starts = models.DateField()
    ends = models.DateField()
    position = models.PositiveIntegerField(
        default=0, help_text="Staff set the order banners show in. Lower shows first."
    )

    class Meta:
        ordering = ("position", "starts")

    def __str__(self) -> str:
        return self.words

    def clean(self) -> None:
        super().clean()
        if self.starts is not None and self.ends is not None and self.starts > self.ends:
            raise ValidationError({"ends": "The end date cannot be before the start date."})

    def is_current(self, today: date | None = None) -> bool:
        today = today if today is not None else timezone.localdate()
        return self.starts <= today <= self.ends
