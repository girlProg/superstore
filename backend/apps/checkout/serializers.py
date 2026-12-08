from typing import Any, ClassVar

from rest_framework import serializers

from apps.catalog.models import Product
from apps.checkout.models import (
    MISSING_ITEM_CHOICES,
    FulfilmentMode,
    Order,
    OrderItem,
    OrderStatus,
    PaymentMethod,
)


class CheckoutItemSerializer(serializers.Serializer[Any]):
    """One item as the phone sends it, in the same shape the basket prices it."""

    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.IntegerField(min_value=1)
    missing_item_choice = serializers.ChoiceField(choices=MISSING_ITEM_CHOICES)


class AddressSerializer(serializers.Serializer[Any]):
    street = serializers.CharField(max_length=255)
    area = serializers.CharField(max_length=100)
    landmark = serializers.CharField(max_length=255, required=False, allow_blank=True)


class CheckoutSerializer(serializers.Serializer[Any]):
    items = CheckoutItemSerializer(many=True, allow_empty=False)
    fulfilment_mode = serializers.ChoiceField(choices=FulfilmentMode.choices)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices)
    phone = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    address = AddressSerializer()
    delivery_at = serializers.DateTimeField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["fulfilment_mode"] == FulfilmentMode.CONFIRM_FIRST and not attrs.get("email"):
            message = "An email address is needed to confirm an order's items first."
            raise serializers.ValidationError({"email": message})
        return attrs


class OrderItemSerializer(serializers.ModelSerializer[OrderItem]):
    product = serializers.UUIDField(source="product_id")
    line_total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields: ClassVar = [
            "product",
            "name",
            "size",
            "unit_price",
            "quantity",
            "missing_item_choice",
            "is_available",
            "line_total",
        ]


class BankTransferDetailsSerializer(serializers.Serializer[Any]):
    bank = serializers.CharField(source="bank_name")
    account_name = serializers.CharField(source="bank_account_name")
    account_number = serializers.CharField(source="bank_account_number")
    reference = serializers.CharField()


class OrderSerializer(serializers.ModelSerializer[Order]):
    """An order as its own private page, the checkout response and the dashboard show it."""

    items = OrderItemSerializer(many=True, read_only=True)
    total = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    pay_url = serializers.SerializerMethodField()
    bank_transfer = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields: ClassVar = [
            "id",
            "number",
            "status",
            "fulfilment_mode",
            "payment_method",
            "customer_phone",
            "customer_email",
            "address_street",
            "address_area",
            "address_landmark",
            "delivery_at",
            "subtotal",
            "confirmed_total",
            "total",
            "items",
            "pay_url",
            "bank_transfer",
            "created_at",
        ]

    def get_pay_url(self, order: Order) -> str | None:
        if order.payment_method != PaymentMethod.PAYSTACK:
            return None
        if order.status != OrderStatus.AWAITING_PAYMENT:
            return None
        return order.paystack_authorization_url or None

    def get_bank_transfer(self, order: Order) -> dict[str, str] | None:
        from apps.store.models import StoreSettings  # noqa: PLC0415 (avoids an app-loading cycle)

        if order.payment_method != PaymentMethod.BANK_TRANSFER:
            return None
        if order.status not in {OrderStatus.AWAITING_PAYMENT, OrderStatus.PAID}:
            return None
        store = StoreSettings.objects.first() or StoreSettings()
        return BankTransferDetailsSerializer(
            {
                "bank_name": store.bank_name,
                "bank_account_name": store.bank_account_name,
                "bank_account_number": store.bank_account_number,
                "reference": order.number,
            }
        ).data


class MarkItemAvailableSerializer(serializers.Serializer[Any]):
    is_available = serializers.BooleanField()
