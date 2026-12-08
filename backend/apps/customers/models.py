import uuid
from typing import ClassVar

from django.db import models


class ContactType(models.TextChoices):
    EMAIL = "email"
    PHONE = "phone"


class Customer(models.Model):
    """A customer's account. Created the moment they first verify a code (FR-03).

    No password: each row is reached by its email or its phone number, never both
    at once, since a customer signs in through one channel at a time.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    email = models.EmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=20, unique=True, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=models.Q(email__isnull=False) | models.Q(phone__isnull=False),
                name="customers_customer_has_email_or_phone",
            ),
        ]

    def __str__(self) -> str:
        return self.email or self.phone or str(self.id)


class OneTimeCode(models.Model):
    """One code sent to an email address or a phone number, hashed, never the code itself.

    Signing in, or requesting a fresh code for the same contact, voids every other
    code for that contact by setting its `consumed_at` too.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    contact_type = models.CharField(max_length=5, choices=ContactType.choices)
    contact = models.CharField(max_length=255)
    code_hash = models.CharField(max_length=255)
    attempts = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes: ClassVar = [
            models.Index(fields=["contact_type", "contact", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.contact_type} code for {self.contact}"


class Address(models.Model):
    """A delivery address a customer saved, in the shape FR-05's checkout also uses.

    `area` is free text until FR-14's list of areas exists.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="addresses")
    street_address = models.CharField(max_length=255)
    area = models.CharField(max_length=100)
    landmark = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"{self.street_address}, {self.area}"


class CustomerBasket(models.Model):
    """The basket a customer's phone held, carried into their account at sign-in.

    Holds raw items only (never a price): the shop re-prices them, as the phone-held
    basket always does (FR-04).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    customer = models.OneToOneField(Customer, on_delete=models.CASCADE, related_name="basket")
    items = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.customer}'s saved basket"
