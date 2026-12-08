from typing import TYPE_CHECKING, Any, ClassVar

from rest_framework import serializers

from apps.catalog.models import Product
from apps.checkout import slots
from apps.checkout.models import (
    MISSING_ITEM_CHOICES,
    Fulfilment,
    Order,
    OrderItem,
    PaymentMethod,
)

if TYPE_CHECKING:
    from apps.store.models import StoreSettings


class CheckoutItemSerializer(serializers.Serializer[Any]):
    """One item as the phone sends it, in the same shape the basket prices it."""

    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.IntegerField(min_value=1)
    missing_item_choice = serializers.ChoiceField(choices=MISSING_ITEM_CHOICES)


class AddressSerializer(serializers.Serializer[Any]):
    street_address = serializers.CharField(max_length=255)
    area = serializers.CharField(max_length=100)
    landmark = serializers.CharField(max_length=255, required=False, allow_blank=True)


class DeliverySlotSerializer(serializers.Serializer[Any]):
    date = serializers.DateField()
    start = serializers.TimeField(format="%H:%M", input_formats=["%H:%M"])


class OfferedSlotSerializer(serializers.Serializer[Any]):
    date = serializers.DateField()
    start = serializers.TimeField(format="%H:%M")
    end = serializers.TimeField(format="%H:%M")


class DeliverySlotsResponseSerializer(serializers.Serializer[Any]):
    slots = OfferedSlotSerializer(many=True)


class CheckoutSerializer(serializers.Serializer[Any]):
    items = CheckoutItemSerializer(many=True, allow_empty=False)
    fulfilment = serializers.ChoiceField(choices=Fulfilment.choices)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices)
    phone = serializers.CharField(max_length=20)
    email = serializers.EmailField(required=False, allow_blank=True)
    address = AddressSerializer()
    delivery_slot = DeliverySlotSerializer()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if attrs["fulfilment"] == Fulfilment.CONFIRM_FIRST and not attrs.get("email"):
            message = "An email address is needed to confirm an order's items first."
            raise serializers.ValidationError({"email": message})
        store: StoreSettings = self.context["store"]

        has_bank_details = store.bank_name and store.bank_account_name and store.bank_account_number
        if attrs["payment_method"] == PaymentMethod.BANK_TRANSFER and not has_bank_details:
            message = "The store has not set its bank details yet."
            raise serializers.ValidationError({"payment_method": message})

        slot = attrs["delivery_slot"]
        if not slots.is_offered(date=slot["date"], start=slot["start"], store=store):
            message = "This delivery slot is not currently offered."
            raise serializers.ValidationError({"delivery_slot": message})
        return attrs


class OrderItemSerializer(serializers.ModelSerializer[OrderItem]):
    product = serializers.UUIDField(source="product_id")

    class Meta:
        model = OrderItem
        fields: ClassVar = [
            "product",
            "name",
            "size",
            "price",
            "quantity",
            "missing_item_choice",
            "available",
        ]


class OrderSerializer(serializers.ModelSerializer[Order]):
    """An order as its own private page, the checkout response and the dashboard show it."""

    items = OrderItemSerializer(many=True, read_only=True)
    phone = serializers.CharField(source="customer_phone", read_only=True)
    email = serializers.CharField(source="customer_email", read_only=True)
    address = serializers.SerializerMethodField()
    delivery_slot = serializers.SerializerMethodField()
    payment = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields: ClassVar = [
            "id",
            "reference",
            "status",
            "fulfilment",
            "payment_method",
            "phone",
            "email",
            "address",
            "delivery_slot",
            "subtotal",
            "confirmed_total",
            "items",
            "payment",
            "created_at",
        ]

    def get_address(self, order: Order) -> dict[str, str]:
        return {
            "street_address": order.street_address,
            "area": order.area,
            "landmark": order.landmark,
        }

    def get_delivery_slot(self, order: Order) -> dict[str, str]:
        return {
            "date": order.delivery_date.isoformat(),
            "start": order.delivery_start.strftime("%H:%M"),
        }

    def get_payment(self, order: Order) -> dict[str, str] | None:
        from apps.checkout.services import payment_payload  # noqa: PLC0415 (avoids a cycle)

        return payment_payload(order)


class OwnOrderSerializer(serializers.ModelSerializer[Order]):
    """An order as a signed-in customer's own past orders list shows it."""

    placed_at = serializers.DateTimeField(source="created_at", read_only=True)

    class Meta:
        model = Order
        fields: ClassVar = ["id", "reference", "status", "subtotal", "confirmed_total", "placed_at"]


class OwnOrderListSerializer(serializers.Serializer[Any]):
    orders = OwnOrderSerializer(many=True)


class MarkItemAvailableSerializer(serializers.Serializer[Any]):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    available = serializers.BooleanField()


class StaffOrderItemsSerializer(serializers.Serializer[Any]):
    items = MarkItemAvailableSerializer(many=True, allow_empty=False)
