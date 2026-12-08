import uuid
from typing import ClassVar

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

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
