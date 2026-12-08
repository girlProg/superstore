import uuid
from typing import TYPE_CHECKING, ClassVar

from django.db import models

from apps.catalog.models import Product
from apps.checkout.numbers import random_order_reference

if TYPE_CHECKING:
    from decimal import Decimal

# The shop's three choices for a missing item, in the order they are offered. FR-06 and
# FR-07 act on the choice; this ticket only records it against the order item.
MISSING_ITEM_CHOICES = ("swap", "refund", "ask")


class Fulfilment(models.TextChoices):
    PAY_NOW = "pay_now"
    CONFIRM_FIRST = "confirm_first"


class PaymentMethod(models.TextChoices):
    PAYSTACK = "paystack"
    BANK_TRANSFER = "bank_transfer"


class OrderStatus(models.TextChoices):
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    AWAITING_PAYMENT = "awaiting_payment"
    PAID = "paid"


def generate_order_reference() -> str:
    while True:
        reference = random_order_reference()
        if not Order.objects.filter(reference=reference).exists():
            return reference


class Order(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    # Read out by a customer or a staff member; the id above is the unguessable one, and
    # also Paystack's own reference for this order's payment.
    reference = models.CharField(max_length=8, unique=True, editable=False)
    status = models.CharField(
        max_length=21, choices=OrderStatus.choices, default=OrderStatus.AWAITING_CONFIRMATION
    )
    fulfilment = models.CharField(max_length=14, choices=Fulfilment.choices)
    payment_method = models.CharField(max_length=14, choices=PaymentMethod.choices)

    customer_phone = models.CharField(max_length=20)
    # Required only for Confirm first, so the store can send the confirmed total.
    customer_email = models.EmailField(blank=True)

    street_address = models.CharField(max_length=255)
    area = models.CharField(max_length=100)
    landmark = models.CharField(max_length=255, blank=True)

    delivery_date = models.DateField()
    # The one-hour slot's first minute; its last is an hour later.
    delivery_start = models.TimeField()

    # What the basket priced at checkout. Never trusted from the phone: computed from
    # each product's price at the moment the order was placed.
    subtotal = models.DecimalField(max_digits=14, decimal_places=2)
    # Set once staff confirm a Confirm first order; what the customer is actually asked
    # to pay. Equal to the subtotal for Pay now.
    confirmed_total = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)

    paystack_authorization_url = models.URLField(blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return self.reference

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.reference:
            self.reference = generate_order_reference()
        super().save(*args, **kwargs)  # type: ignore[arg-type]

    @property
    def total(self) -> Decimal:
        return self.confirmed_total if self.confirmed_total is not None else self.subtotal

    @property
    def paystack_reference(self) -> str:
        """Paystack's own reference for this order: the id itself, never guessed."""
        return str(self.id)


class OrderItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="+")

    # The shelf's details at the moment of the order, kept even if the product changes
    # or is removed later.
    name = models.CharField(max_length=200)
    size = models.CharField(max_length=50, blank=True)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField()

    missing_item_choice = models.CharField(
        max_length=6, choices=[(choice, choice) for choice in MISSING_ITEM_CHOICES]
    )
    # Set by staff while confirming a Confirm first order. Null until they do.
    available = models.BooleanField(null=True, default=None)

    class Meta:
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1),
                name="checkout_orderitem_quantity_at_least_one",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.quantity} x {self.name}"

    @property
    def line_total(self) -> Decimal:
        return self.price * self.quantity
